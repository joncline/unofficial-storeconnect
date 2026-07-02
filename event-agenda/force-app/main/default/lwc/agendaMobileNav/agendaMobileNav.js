import { LightningElement, api } from 'lwc';

/**
 * @description Fixed bottom navigation bar shown only on mobile (<768px).
 *              Fires 'navchange' with detail { view } on tab selection.
 */
export default class AgendaMobileNav extends LightningElement {
    @api currentView = 'schedule';

    _navItemClass(view) {
        return this.currentView === view ? 'nav-item nav-item--active' : 'nav-item';
    }

    get exploreClass()  { return this._navItemClass('explore'); }
    get scheduleClass() { return this._navItemClass('schedule'); }
    get myagendaClass() { return this._navItemClass('myagenda'); }
    get roomsClass()    { return this._navItemClass('rooms'); }
    get profileClass()  { return this._navItemClass('profile'); }

    handleNavClick(evt) {
        const view = evt.currentTarget.dataset.view;
        this.dispatchEvent(new CustomEvent('navchange', {
            bubbles: true, composed: true,
            detail: { view }
        }));
    }
}
