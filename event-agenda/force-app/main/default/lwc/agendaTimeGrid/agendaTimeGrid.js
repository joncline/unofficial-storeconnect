import { LightningElement, api } from 'lwc';

const MINS_PER_ROW  = 5;
const PX_PER_ROW    = 8;  // 8px per 5-min row → 1 hr = 96px

export default class AgendaTimeGrid extends LightningElement {
    @api locations     = [];
    @api minStartEpoch = 0;
    @api maxEndEpoch   = 0;
    @api selectedTrack = null;
    @api nowEpoch      = Date.now();
    @api hasHiddenPastSessions = false;

    _sessions = [];
    @api
    get sessions()    { return this._sessions; }
    set sessions(val) { this._sessions = val || []; }

    _optimisticFavorites = new Set();
    @api
    get optimisticFavorites()    { return this._optimisticFavorites; }
    set optimisticFavorites(val) {
        this._optimisticFavorites = val instanceof Set ? val : new Set(val || []);
    }

    // ─── Grid dimensions ──────────────────────────────────────────────────────

    get locationCount()   { return this.locations?.length || 1; }
    get locationColMap() {
        const map = new Map();
        (this.locations || []).forEach((loc, i) => map.set(loc.id, i + 1));
        return map;
    }

    get totalGridRows() {
        if (!this.minStartEpoch || !this.maxEndEpoch) return (60 / MINS_PER_ROW) * 8;
        const totalMins = Math.ceil((this.maxEndEpoch - this.minStartEpoch) / 60000);
        return Math.ceil(totalMins / MINS_PER_ROW) + 4;
    }

    get gridOuterStyle()   { return `--location-count: ${this.locationCount};`; }
    get gridHeaderStyle()  { return `grid-template-columns: 80px repeat(${this.locationCount}, 1fr);`; }
    get gridBodyStyle()    { return `grid-template-columns: 80px 1fr;`; }
    get sessionsGridStyle() {
        return [
            `grid-template-columns: repeat(${this.locationCount}, 1fr);`,
            `grid-auto-rows: ${PX_PER_ROW}px;`,
        ].join(' ');
    }

    // ─── Filtered sessions ────────────────────────────────────────────────────

    get filteredSessions() {
        if (!this.selectedTrack) return this._sessions || [];
        return (this._sessions || []).filter(s =>
            s.trackName === this.selectedTrack || s.isGlobal
        );
    }

    get globalSessions() {
        return this.filteredSessions
            .filter(s => s.isGlobal)
            .map(s => ({
                session: { ...s, isFavorited: this._optimisticFavorites.has(s.id) }
            }));
    }

    get locationSessions() {
        return this.filteredSessions.filter(s => !s.isGlobal && s.locationId);
    }

    get hasGlobalSessions() { return this.globalSessions.length > 0; }

    // ─── Session positioning (location sessions only) ─────────────────────────

    get allSessionsWithPosition() {
        const colMap   = this.locationColMap;
        const minEpoch = this.minStartEpoch;

        return this.locationSessions
            .map(s => {
                const rowStart = Math.round((s.startEpoch - minEpoch) / 60000 / MINS_PER_ROW) + 1;
                const rowSpan  = Math.max(1, Math.round(s.durationMinutes / MINS_PER_ROW));
                const rowEnd   = rowStart + rowSpan;
                const colIndex = colMap.get(s.locationId);
                if (!colIndex) return null;

                return {
                    session: { ...s, isFavorited: this._optimisticFavorites.has(s.id) },
                    style: `grid-column: ${colIndex} / ${colIndex + 1}; grid-row: ${rowStart} / ${rowEnd}; padding: 3px;`
                };
            })
            .filter(Boolean);
    }

    get isEmpty() { return this.filteredSessions.length === 0; }

    // ─── Time labels ──────────────────────────────────────────────────────────

    get timeLabels() {
        if (!this.minStartEpoch || !this.maxEndEpoch) return [];
        const labels  = [];
        const startMs = this.minStartEpoch;
        const endMs   = this.maxEndEpoch;
        let currentMs = startMs - (startMs % 3600000);

        while (currentMs <= endMs) {
            const rowStart = Math.round((currentMs - startMs) / 60000 / MINS_PER_ROW) + 1;
            if (rowStart >= 1) {
                const d      = new Date(currentMs);
                const hours  = d.getHours();
                const mins   = String(d.getMinutes()).padStart(2, '0');
                const ampm   = hours < 12 ? 'AM' : 'PM';
                const hourH  = String(hours % 12 || 12).padStart(2, '0');
                labels.push({
                    epoch:    currentMs,
                    hourText: `${hourH}:${mins}`,
                    ampm,
                    style:    `grid-row: ${rowStart};`
                });
            }
            currentMs += 3600000;
        }
        return labels;
    }

    // ─── Row guides ───────────────────────────────────────────────────────────

    get gridRowGuides() {
        if (!this.minStartEpoch || !this.maxEndEpoch) return [];
        const guides  = [];
        const startMs = this.minStartEpoch;
        const endMs   = this.maxEndEpoch;
        let currentMs = startMs - (startMs % 3600000);

        while (currentMs <= endMs) {
            const row = Math.round((currentMs - startMs) / 60000 / MINS_PER_ROW) + 1;
            if (row >= 1) {
                guides.push({
                    row,
                    style: `grid-column: 1 / -1; grid-row: ${row};`
                });
            }
            currentMs += 3600000;
        }
        return guides;
    }

    // ─── Event forwarders ─────────────────────────────────────────────────────

    handleFavoriteForward(evt) {
        this.dispatchEvent(new CustomEvent('favoritesession', {
            bubbles: true, composed: true, detail: evt.detail
        }));
    }

    handleSpeakerForward(evt) {
        this.dispatchEvent(new CustomEvent('openspeaker', {
            bubbles: true, composed: true, detail: evt.detail
        }));
    }
}
