import { LightningElement, api, wire, track } from 'lwc';
import { ShowToastEvent } from 'lightning/platformShowToastEvent';
import { refreshApex } from '@salesforce/apex';
import getEventData      from '@salesforce/apex/AgendaSessionController.getEventData';
import getPersonalAgenda from '@salesforce/apex/AgendaSessionController.getPersonalAgenda';
import addFavorite       from '@salesforce/apex/AgendaSessionController.addFavorite';
import removeFavorite    from '@salesforce/apex/AgendaSessionController.removeFavorite';

export default class AgendaBuilder extends LightningElement {
    @api eventId;
    @api recordId;

    @track currentView        = 'schedule'; // 'schedule' | 'myagenda'
    @track showPastSessions   = false;
    @track selectedTrack      = null;
    @track selectedSpeakerId  = null;
    @track nowEpoch           = Date.now();
    @track selectedDayIndex   = 0;

    @track _optimisticFavorites = new Set();

    _wiredEventResult;
    _wiredPersonalResult;
    _nowInterval;
    _mq;
    _mqListener;

    @wire(getEventData, { eventId: '$resolvedEventId', showPast: '$showPastSessions' })
    wiredEvent(result) {
        this._wiredEventResult = result;
        if (result.data) {
            this._optimisticFavorites = new Set(result.data.userFavoriteIds || []);
        }
    }

    @wire(getPersonalAgenda, { eventId: '$resolvedEventId' })
    wiredPersonal(result) {
        this._wiredPersonalResult = result;
    }

    connectedCallback() {
        this._nowInterval = setInterval(() => { this.nowEpoch = Date.now(); }, 60000);
    }

    disconnectedCallback() {
        clearInterval(this._nowInterval);
        if (this._mq && this._mqListener) {
            this._mq.removeEventListener('change', this._mqListener);
        }
    }

    // ─── Resolved event ID ────────────────────────────────────────────────────

    get resolvedEventId() {
        return this.eventId || this.recordId;
    }

    // ─── Loading / error state ────────────────────────────────────────────────

    get isLoading() {
        return !this._wiredEventResult || (!this._wiredEventResult.data && !this._wiredEventResult.error);
    }

    get hasError()   { return !!this._wiredEventResult?.error; }
    get hasData()    { return !!this._wiredEventResult?.data; }

    get errorMessage() {
        return this._wiredEventResult?.error?.body?.message || 'An unexpected error occurred.';
    }

    // ─── Core data ────────────────────────────────────────────────────────────

    get eventData()  { return this._wiredEventResult?.data?.event; }
    get locations()  { return this._wiredEventResult?.data?.locations || []; }
    get sessions()   { return this._wiredEventResult?.data?.sessions || []; }
    get tracks()     { return this._wiredEventResult?.data?.tracks || []; }

    get optimisticFavoritesArray() { return [...this._optimisticFavorites]; }

    get trackColors() {
        const map = {};
        (this.sessions || []).forEach(s => {
            if (s.trackName && s.trackColor) map[s.trackName] = s.trackColor;
        });
        return map;
    }

    get personalSessions()  { return this._wiredPersonalResult?.data || []; }
    get isPersonalLoading() { return !this._wiredPersonalResult?.data && !this._wiredPersonalResult?.error; }
    get hasHiddenPastSessions() { return !this.showPastSessions; }

    // ─── View state ───────────────────────────────────────────────────────────

    get isScheduleView() { return this.currentView === 'schedule'; }
    get isMyAgendaView()  { return this.currentView === 'myagenda'; }

    // ─── Day tabs ─────────────────────────────────────────────────────────────

    get _uniqueDays() {
        return [...new Set(
            (this.sessions || [])
                .map(s => s.startEpoch ? new Date(s.startEpoch).toISOString().slice(0, 10) : null)
                .filter(Boolean)
        )].sort();
    }

    get dayTabs() {
        const days = this._uniqueDays;
        const fmt  = { weekday: 'short', month: 'short', day: 'numeric' };
        return days.map((dateStr, i) => ({
            index:    i,
            label:    new Date(dateStr + 'T12:00:00Z').toLocaleDateString([], fmt),
            isActive: i === this.selectedDayIndex,
            cssClass: i === this.selectedDayIndex ? 'day-tab day-tab--active' : 'day-tab'
        }));
    }

    get hasDayTabs() { return this.dayTabs.length > 1; }

    get sessionsForDay() {
        const days = this._uniqueDays;
        if (!days.length) return this.sessions;
        const targetDate = days[this.selectedDayIndex] || days[0];
        return (this.sessions || []).filter(s => {
            if (!s.startEpoch) return true;
            return new Date(s.startEpoch).toISOString().slice(0, 10) === targetDate;
        });
    }

    get minStartEpochForDay() {
        const epochs = this.sessionsForDay.map(s => s.startEpoch).filter(Boolean);
        return epochs.length ? Math.min(...epochs) : (this._wiredEventResult?.data?.minStartEpoch || 0);
    }

    get maxEndEpochForDay() {
        const epochs = this.sessionsForDay.map(s => s.endEpoch).filter(Boolean);
        return epochs.length ? Math.max(...epochs) : (this._wiredEventResult?.data?.maxEndEpoch || 0);
    }

    // ─── Stats ────────────────────────────────────────────────────────────────

    get sessionStats() {
        const sessions    = this.sessionsForDay;
        const speakerIds  = new Set();
        const locationIds = new Set();
        sessions.forEach(s => {
            (s.speakers || []).forEach(sp => speakerIds.add(sp.id));
            if (s.locationId) locationIds.add(s.locationId);
        });
        return {
            sessionCount: sessions.length,
            speakerCount: speakerIds.size,
            roomCount:    locationIds.size
        };
    }

    // ─── Event handlers ───────────────────────────────────────────────────────

    handleDayTabClick(evt) {
        this.selectedDayIndex = parseInt(evt.currentTarget.dataset.index, 10);
        this.selectedTrack    = null;
    }

    handleToggleView(evt) {
        const newView = evt.detail?.view;
        if (newView === 'schedule' || newView === 'myagenda') {
            this.currentView = newView;
        } else {
            this.currentView = this.currentView === 'schedule' ? 'myagenda' : 'schedule';
        }
    }

    handleNavChange(evt) {
        const view = evt.detail?.view;
        if (view === 'schedule' || view === 'myagenda') {
            this.currentView = view;
        }
    }

    handleFilterTrack(evt)   { this.selectedTrack = evt.detail.track; }
    handleToggleShowPast(evt) { this.showPastSessions = evt.detail.showPast; }
    handleOpenSpeaker(evt)   { this.selectedSpeakerId = evt.detail.speakerId; }
    handleCloseSpeakerModal() { this.selectedSpeakerId = null; }
    handleRetry()            { refreshApex(this._wiredEventResult); }

    async handleFavoriteSession(evt) {
        const { sessionId, isFavorited } = evt.detail;
        const previousState = new Set(this._optimisticFavorites);

        // Optimistic update
        if (isFavorited) {
            this._optimisticFavorites.delete(sessionId);
        } else {
            this._optimisticFavorites.add(sessionId);
        }
        this._optimisticFavorites = new Set(this._optimisticFavorites);

        try {
            if (isFavorited) {
                await removeFavorite({ sessionId });
            } else {
                await addFavorite({ sessionId });
            }
            await Promise.all([
                refreshApex(this._wiredEventResult),
                refreshApex(this._wiredPersonalResult)
            ]);
        } catch (error) {
            this._optimisticFavorites = previousState;
            this.dispatchEvent(new ShowToastEvent({
                title:   'Error updating favorite',
                message: error?.body?.message || 'Please try again.',
                variant: 'error'
            }));
        }
    }
}
