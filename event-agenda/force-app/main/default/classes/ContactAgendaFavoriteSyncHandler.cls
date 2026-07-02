/**
 * Syncs the JSON list of favorited sessions stored on Contact.AgendaFavorites__c
 * (written by the StoreConnect storefront, as the authenticated customer) into
 * relational AgendaFavorite__c rows. This keeps favorites reportable and lets them
 * roll up to AgendaSession__c.FavoriteCount__c.
 *
 * Source of truth: Contact.AgendaFavorites__c — a JSON array of AgendaSession__c IDs.
 * The handler diffs that desired list against the Contact's existing AgendaFavorite__c
 * rows and inserts/deletes only the difference. Runs `without sharing` so favorites are
 * managed regardless of the storefront customer's record visibility.
 *
 * Malformed JSON or non-session IDs are ignored so a bad storefront write can never
 * block the Contact save itself.
 */
public without sharing class ContactAgendaFavoriteSyncHandler {

    // Recursion guard: the handler writes a normalized value back to the Contact, which
    // re-fires this trigger. Skip the self-triggered pass.
    @TestVisible
    private static Boolean suppressRecursion = false;

    /**
     * @param newList Trigger.new Contacts (after insert / after update)
     * @param oldMap  Trigger.oldMap (null on insert)
     */
    public static void syncFavorites(List<Contact> newList, Map<Id, Contact> oldMap) {
        if (suppressRecursion) {
            return;
        }
        Map<Id, Contact> newById = new Map<Id, Contact>(newList);
        // Only act on contacts whose favorites JSON actually changed.
        Map<Id, Set<Id>> desiredByContact = new Map<Id, Set<Id>>();
        for (Contact c : newList) {
            String newVal = c.AgendaFavorites__c;
            String oldVal = (oldMap == null) ? null : oldMap.get(c.Id).AgendaFavorites__c;
            if (newVal == oldVal) {
                continue;
            }
            desiredByContact.put(c.Id, parseSessionIds(newVal));
        }
        if (desiredByContact.isEmpty()) {
            return;
        }

        // Index existing favorites: contactId → (sessionId → record).
        Map<Id, Map<Id, AgendaFavorite__c>> existingByContact = new Map<Id, Map<Id, AgendaFavorite__c>>();
        for (AgendaFavorite__c fav : [
            SELECT Id, Contact__c, AgendaSession__c
            FROM AgendaFavorite__c
            WHERE Contact__c IN :desiredByContact.keySet()
        ]) {
            if (!existingByContact.containsKey(fav.Contact__c)) {
                existingByContact.put(fav.Contact__c, new Map<Id, AgendaFavorite__c>());
            }
            existingByContact.get(fav.Contact__c).put(fav.AgendaSession__c, fav);
        }

        List<AgendaFavorite__c> toInsert = new List<AgendaFavorite__c>();
        List<AgendaFavorite__c> toDelete = new List<AgendaFavorite__c>();

        for (Id contactId : desiredByContact.keySet()) {
            Set<Id> desired = desiredByContact.get(contactId);
            Map<Id, AgendaFavorite__c> existing = existingByContact.containsKey(contactId)
                ? existingByContact.get(contactId)
                : new Map<Id, AgendaFavorite__c>();

            // Add sessions newly favorited.
            for (Id sessionId : desired) {
                if (!existing.containsKey(sessionId)) {
                    toInsert.add(new AgendaFavorite__c(
                        Contact__c       = contactId,
                        AgendaSession__c = sessionId,
                        FavoritedAt__c   = System.now()
                    ));
                }
            }
            // Remove favorites no longer in the desired list.
            for (Id sessionId : existing.keySet()) {
                if (!desired.contains(sessionId)) {
                    toDelete.add(existing.get(sessionId));
                }
            }
        }

        if (!toInsert.isEmpty()) {
            insert toInsert;
        }
        if (!toDelete.isEmpty()) {
            delete toDelete;
        }

        // Defence-in-depth: the storefront writes whatever the user POSTs into
        // AgendaFavorites__c (arbitrary, attacker-controlled text — a stored prompt-
        // injection vector if anything ever feeds the raw field to an LLM). Overwrite it
        // with the validated, canonical list of session IDs so the persisted blob can
        // only ever contain real AgendaSession__c IDs.
        List<Contact> toNormalize = new List<Contact>();
        for (Id contactId : desiredByContact.keySet()) {
            List<String> cleanIds = new List<String>();
            for (Id sid : desiredByContact.get(contactId)) {
                cleanIds.add(String.valueOf(sid));
            }
            cleanIds.sort(); // deterministic canonical form
            String cleanJson = JSON.serialize(cleanIds);
            String raw = newById.get(contactId).AgendaFavorites__c;
            // Decode the HTML entities StoreConnect stores so the comparison is fair.
            String decoded = (raw == null)
                ? ''
                : raw.replace('&quot;', '"').replace('&#34;', '"');
            if (decoded != cleanJson) {
                toNormalize.add(new Contact(Id = contactId, AgendaFavorites__c = cleanJson));
            }
        }
        if (!toNormalize.isEmpty()) {
            suppressRecursion = true;
            update toNormalize;
        }
    }

    /**
     * Parses a JSON array of AgendaSession__c IDs, keeping only well-formed IDs that
     * belong to AgendaSession__c. Anything else (malformed JSON, wrong object type,
     * stray values) is silently skipped.
     */
    @TestVisible
    private static Set<Id> parseSessionIds(String raw) {
        Set<Id> ids = new Set<Id>();
        if (String.isBlank(raw)) {
            return ids;
        }
        // StoreConnect HTML-encodes quotes when storing form-submitted values, so the
        // JSON arrives as [&quot;id&quot;,...] rather than ["id",...]. Decode before parsing.
        raw = raw.replace('&quot;', '"').replace('&#34;', '"').replace('&#039;', '\'');
        List<Object> items;
        try {
            items = (List<Object>) JSON.deserializeUntyped(raw);
        } catch (Exception e) {
            return ids; // not a JSON array — treat as no favorites
        }
        Schema.SObjectType sessionType = AgendaSession__c.SObjectType;
        for (Object item : items) {
            if (item == null) {
                continue;
            }
            try {
                Id candidate = Id.valueOf(String.valueOf(item));
                if (candidate.getSObjectType() == sessionType) {
                    ids.add(candidate);
                }
            } catch (Exception ignore) {
                // skip values that aren't valid IDs
            }
        }
        return ids;
    }
}
