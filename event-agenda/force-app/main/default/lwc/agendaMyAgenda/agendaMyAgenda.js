import { LightningElement, api, track } from 'lwc';

/**
 * @description Personal agenda view — desktop sidebar+grid and mobile timeline.
 *              Displays sessions favorited by the current user.
 */
export default class AgendaMyAgenda extends LightningElement {
    @api sessions   = [];
    @api nowEpoch   = Date.now();
    @api isLoading  = false;

    @track _selectedDayIndex = 0;

    // ─── Day tabs (derived from sessions) ─────────────────────────────────────

    get _uniqueDays() {
        return [...new Set(
            (this.sessions || [])
                .map(s => s.startEpoch ? new Date(s.startEpoch).toISOString().slice(0, 10) : null)
                .filter(Boolean)
        )].sort();
    }

    get dayTabs() {
        return this._uniqueDays.map((dateStr, i) => {
            const sessionsOnDay = (this.sessions || []).filter(s =>
                s.startEpoch && new Date(s.startEpoch).toISOString().slice(0, 10) === dateStr
            );
            const isActive = i === this._selectedDayIndex;
            return {
                index:        i,
                label:        `Day ${String(i + 1).padStart(2, '0')}`,
                isActive,
                sessionCount: sessionsOnDay.length,
                cssClass:     isActive ? 'day-btn day-btn--active' : 'day-btn',
                badgeClass:   isActive ? 'day-count day-count--active' : 'day-count'
            };
        });
    }

    get hasDayTabs() { return this._uniqueDays.length > 1; }

    get sessionsForDay() {
        const days = this._uniqueDays;
        if (!days.length) return (this.sessions || []).slice().sort((a, b) => (a.startEpoch || 0) - (b.startEpoch || 0));
        const targetDate = days[this._selectedDayIndex] || days[0];
        return (this.sessions || [])
            .filter(s => !s.startEpoch || new Date(s.startEpoch).toISOString().slice(0, 10) === targetDate)
            .sort((a, b) => (a.startEpoch || 0) - (b.startEpoch || 0));
    }

    // ─── Stats ────────────────────────────────────────────────────────────────

    get totalContentHours() {
        const totalMins = (this.sessionsForDay || []).reduce((acc, s) => acc + (s.durationMinutes || 0), 0);
        return (totalMins / 60).toFixed(1);
    }

    // ─── State ────────────────────────────────────────────────────────────────

    get hasSessions() { return !this.isLoading && (this.sessionsForDay || []).length > 0; }
    get isEmpty()     { return !this.isLoading && (this.sessionsForDay || []).length === 0; }

    // ─── Next up ──────────────────────────────────────────────────────────────

    get nextUpSession() {
        const in30Mins = this.nowEpoch + 30 * 60 * 1000;
        return (this.sessionsForDay || []).find(s =>
            s.startEpoch > this.nowEpoch && s.startEpoch <= in30Mins
        ) || null;
    }

    get nextUpMinutes() {
        if (!this.nextUpSession) return 0;
        return Math.round((this.nextUpSession.startEpoch - this.nowEpoch) / 60000);
    }

    // ─── Desktop time blocks ──────────────────────────────────────────────────

    get sessionTimeBlocks() {
        const blockMap = new Map();
        (this.sessionsForDay || []).forEach(s => {
            if (!s.startEpoch) return;
            const d       = new Date(s.startEpoch);
            const hours   = d.getHours();
            const mins    = String(d.getMinutes()).padStart(2, '0');
            const ampm    = hours < 12 ? 'AM' : 'PM';
            const hourStr = String(hours % 12 || 12).padStart(2, '0');
            const timeKey = s.startEpoch.toString();

            if (!blockMap.has(timeKey)) {
                const isPast = s.endEpoch < this.nowEpoch;
                blockMap.set(timeKey, {
                    timeKey,
                    hourText: `${hourStr}:${mins}`,
                    ampm,
                    epoch:    s.startEpoch,
                    cssClass: isPast ? 'time-block time-block--past' : 'time-block',
                    sessions: []
                });
            }
            blockMap.get(timeKey).sessions.push(s);
        });

        return [...blockMap.values()].sort((a, b) => a.epoch - b.epoch);
    }

    // ─── Mobile timeline ──────────────────────────────────────────────────────

    get timelineSessions() {
        const typeColorMap = {
            'Keynote':    '#2b4bb9',
            'Workshop':   '#784b00',
            'Panel':      '#6063ee',
            'Roundtable': '#6063ee',
            'Global':     '#4648d4',
        };
        const fmt = { hour: '2-digit', minute: '2-digit', hour12: false };

        return (this.sessionsForDay || []).map(s => {
            const timeLabel = s.startEpoch
                ? new Date(s.startEpoch).toLocaleTimeString([], fmt)
                : '';
            const dotColor = typeColorMap[s.sessionType] || '#4648d4';
            const isPast   = (s.endEpoch || 0) < this.nowEpoch;
            const isLunch  = s.isGlobal && (s.name || '').toLowerCase().includes('lunch');

            return {
                session:   s,
                timeLabel,
                dotStyle:  `background-color: ${dotColor};`,
                itemClass: isPast || isLunch ? 'timeline-item timeline-item--faded' : 'timeline-item'
            };
        });
    }

    // ─── Mobile date subtitle ──────────────────────────────────────────────────

    get mobileDateSubtitle() {
        const days = this._uniqueDays;
        if (!days.length) return '';
        const dayDate = days[this._selectedDayIndex] || days[0];
        const fmt = { month: 'short', day: 'numeric' };
        const dateStr = new Date(dayDate + 'T12:00:00Z').toLocaleDateString('en-US', fmt);
        return `Day ${String(this._selectedDayIndex + 1).padStart(2, '0')} — ${dateStr}`;
    }

    // ─── Handlers ────────────────────────────────────────────────────────────

    handleDayTabClick(evt) {
        this._selectedDayIndex = parseInt(evt.currentTarget.dataset.index, 10);
        this.dispatchEvent(new CustomEvent('changedaytab', {
            bubbles: true, composed: true,
            detail: { dayIndex: this._selectedDayIndex }
        }));
    }

    handleRemoveFavorite(evt) {
        this.dispatchEvent(new CustomEvent('favoritesession', {
            bubbles: true, composed: true,
            detail: evt.detail
        }));
    }

    handleOpenSpeaker(evt) {
        this.dispatchEvent(new CustomEvent('openspeaker', {
            bubbles: true, composed: true,
            detail: evt.detail
        }));
    }

    handleBrowseSchedule() {
        this.dispatchEvent(new CustomEvent('toggleview', {
            bubbles: true, composed: true,
            detail: { view: 'schedule' }
        }));
    }
}
