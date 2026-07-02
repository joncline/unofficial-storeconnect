import { LightningElement, api, wire } from 'lwc';
import getSpeakerDetail from '@salesforce/apex/AgendaSessionController.getSpeakerDetail';

/**
 * @description Modal dialog showing a speaker's full bio and contact info.
 *              Opened by agendaBuilder when a speaker chip is clicked.
 *              Fires 'close' event upward when dismissed.
 */
export default class AgendaSpeakerModal extends LightningElement {
    @api speakerId;

    speaker     = null;
    isLoading   = true;
    hasError    = false;
    _errorMsg   = '';

    @wire(getSpeakerDetail, { speakerId: '$speakerId' })
    wiredSpeaker({ data, error }) {
        this.isLoading = false;
        if (data) {
            this.speaker  = data;
            this.hasError = false;
        } else if (error) {
            this.hasError = true;
            this._errorMsg = error?.body?.message || 'Unknown error';
            console.error('agendaSpeakerModal error:', error);
        }
    }

    get twitterUrl() {
        return this.speaker?.twitterHandle
            ? `https://twitter.com/${this.speaker.twitterHandle}`
            : '#';
    }

    get mailtoLink() {
        return this.speaker?.email ? `mailto:${this.speaker.email}` : '#';
    }

    handleClose() {
        this.dispatchEvent(new CustomEvent('close', { bubbles: true, composed: true }));
    }

    handleBackdropClick() {
        this.handleClose();
    }

    /** Prevent clicks inside the modal from closing it */
    handleModalClick(evt) {
        evt.stopPropagation();
    }

    connectedCallback() {
        // Trap focus and handle Escape key
        this._keyHandler = (evt) => {
            if (evt.key === 'Escape') this.handleClose();
        };
        document.addEventListener('keydown', this._keyHandler);
    }

    disconnectedCallback() {
        document.removeEventListener('keydown', this._keyHandler);
    }
}
