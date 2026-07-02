/**
 * One trigger per object (Contact). Delegates to ContactAgendaFavoriteSyncHandler,
 * which materializes Contact.AgendaFavorites__c (a JSON list written by the
 * StoreConnect storefront) into relational AgendaFavorite__c rows.
 */
trigger ContactAgendaFavoriteSync on Contact (after insert, after update) {
    ContactAgendaFavoriteSyncHandler.syncFavorites(Trigger.new, Trigger.oldMap);
}
