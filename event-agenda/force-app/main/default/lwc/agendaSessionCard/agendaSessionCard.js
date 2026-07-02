import { LightningElement, api } from 'lwc';

/**
 * @description Reusable session card. Supports two variants:
 *   - 'grid'      (default) — compact card for the time grid
 *   - 'my-agenda' — full card with meta row and remove button for personal agenda
 */
export default class AgendaSessionCard extends LightningElement {
    @api session;
    @api isFavorited = false;
    @api nowEpoch    = Date.now();
    @api variant     = 'grid'; // 'grid' | 'my-agenda'

    // ─── Variant helpers ─────────────────────────────────────────────────────

    get isMyAgendaVariant()  { return this.variant === 'my-agenda'; }
    get showTypeBadge()      { return this.isMyAgendaVariant; }
    get showFavButton()      { return !this.isMyAgendaVariant; }
    get showMeta()           { return this.isMyAgendaVariant; }
    get showRemoveButton()   { return this.isMyAgendaVariant; }
    get showPastText()       { return this.isPast && this.isMyAgendaVariant; }
    get showCompletedBadge() { return this.isPast && !this.isMyAgendaVariant; }

    // ─── State ───────────────────────────────────────────────────────────────

    get isPast()      { return (this.session?.endEpoch || 0) < this.nowEpoch; }
    get hasSpeakers() { return (this.session?.speakers?.length || 0) > 0; }

    // ─── CSS classes ─────────────────────────────────────────────────────────

    get cardClass() {
        const classes = ['session-card'];
        if (this.isPast)            classes.push('session-card--past');
        if (this.isFavorited)       classes.push('session-card--favorited');
        if (this.session?.isGlobal) classes.push('session-card--global');
        if (this.isMyAgendaVariant) classes.push('session-card--my-agenda');
        return classes.join(' ');
    }

    get cardStyle() {
        if (this.isMyAgendaVariant) {
            const color = this.session?.trackColor || '#4648d4';
            return `--track-color: ${color}; border-left-color: ${color};`;
        }
        const color = this.session?.trackColor;
        return color ? `--track-color: ${color};` : '';
    }

    get accentStyle() {
        const color = this.session?.trackColor || '#4648d4';
        return `background-color: ${color};`;
    }

    get trackTextStyle() {
        const color = this.session?.trackColor || '#4648d4';
        return `color: ${color};`;
    }

    get typeBadgeClass() {
        const type = (this.session?.sessionType || 'breakout').toLowerCase().replace(/\s+/g, '-');
        return `type-badge type-badge--${type}`;
    }

    get favoriteButtonClass() {
        return this.isFavorited ? 'fav-btn fav-btn--active' : 'fav-btn';
    }

    get favoriteAriaLabel() {
        return this.isFavorited ? 'Remove from My Agenda' : 'Add to My Agenda';
    }

    // ─── Computed display values ──────────────────────────────────────────────

    get timeRange() {
        if (!this.session?.startEpoch) return '';
        const fmt   = { hour: 'numeric', minute: '2-digit', hour12: true };
        const start = new Date(this.session.startEpoch).toLocaleTimeString([], fmt);
        const end   = new Date(this.session.endEpoch).toLocaleTimeString([], fmt);
        return `${start} \u2013 ${end}`;
    }

    get durationDisplay() {
        const mins = this.session?.durationMinutes || 0;
        if (mins >= 60) {
            const hrs  = Math.floor(mins / 60);
            const rem  = mins % 60;
            return rem > 0 ? `${hrs}h ${rem}min` : `${hrs}h`;
        }
        return `${mins} min`;
    }

    // ─── Event handlers ───────────────────────────────────────────────────────

    handleFavoriteClick(evt) {
        evt.stopPropagation();
        this.dispatchEvent(new CustomEvent('favoritesession', {
            bubbles: true, composed: true,
            detail: { sessionId: this.session.id, isFavorited: this.isFavorited }
        }));
    }

    handleSpeakerClick(evt) {
        evt.stopPropagation();
        const speakerId = evt.currentTarget.dataset.speakerId;
        this.dispatchEvent(new CustomEvent('openspeaker', {
            bubbles: true, composed: true,
            detail: { speakerId }
        }));
    }
}
