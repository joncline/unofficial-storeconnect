import { LightningElement, api } from 'lwc';

/**
 * @description Filter bar with color-dotted track chips and show-past toggle.
 *              Fires events upward — agendaBuilder owns all state.
 */
export default class AgendaFilterBar extends LightningElement {
    @api tracks           = [];
    @api selectedTrack    = null;
    @api showPastSessions = false;
    @api trackColors      = {};

    get isAllSelected() {
        return !this.selectedTrack;
    }

    get allChipClass() {
        return this.isAllSelected ? 'chip chip--all chip--selected' : 'chip chip--all';
    }

    get pastToggleClass() {
        return this.showPastSessions ? 'toggle-btn toggle-btn--on' : 'toggle-btn';
    }

    get trackChips() {
        return (this.tracks || []).map(trackName => {
            const color    = this.trackColors[trackName];
            const selected = this.selectedTrack === trackName;
            let chipStyle  = '';
            if (selected && color) {
                const hex = color.replace('#', '');
                const r   = parseInt(hex.slice(0, 2), 16);
                const g   = parseInt(hex.slice(2, 4), 16);
                const b   = parseInt(hex.slice(4, 6), 16);
                chipStyle = `--chip-color:${color}; background:rgba(${r},${g},${b},.15); border-color:${color}; color:${color};`;
            }
            return {
                name:      trackName,
                isSelected: selected,
                cssClass:  selected ? 'chip chip--track chip--selected' : 'chip chip--track',
                style:     chipStyle,
                dotStyle:  color ? `background:${color};` : 'background:#6b7294;'
            };
        });
    }

    handleAllClick() {
        this.dispatchEvent(new CustomEvent('filtertrack', {
            bubbles: true, composed: true,
            detail: { track: null }
        }));
    }

    handleTrackClick(evt) {
        const track    = evt.currentTarget.dataset.track;
        const newTrack = this.selectedTrack === track ? null : track;
        this.dispatchEvent(new CustomEvent('filtertrack', {
            bubbles: true, composed: true,
            detail: { track: newTrack }
        }));
    }

    handleShowPastChange() {
        this.dispatchEvent(new CustomEvent('toggleshowpast', {
            bubbles: true, composed: true,
            detail: { showPast: !this.showPastSessions }
        }));
    }
}
