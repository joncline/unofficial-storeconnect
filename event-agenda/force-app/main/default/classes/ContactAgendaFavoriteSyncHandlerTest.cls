/**
 * Tests for ContactAgendaFavoriteSyncHandler — the trigger-driven sync of
 * Contact.AgendaFavorites__c (JSON) into AgendaFavorite__c rows.
 */
@isTest
private class ContactAgendaFavoriteSyncHandlerTest {

    /** Creates an active event with `count` Global sessions (no location needed). */
    private static List<AgendaSession__c> makeSessions(Integer count) {
        AgendaEvent__c evt = new AgendaEvent__c(
            Name        = 'Test Event',
            StartDate__c = Date.today(),
            EndDate__c   = Date.today().addDays(2),
            IsActive__c  = true
        );
        insert evt;

        List<AgendaSession__c> sessions = new List<AgendaSession__c>();
        for (Integer i = 0; i < count; i++) {
            sessions.add(new AgendaSession__c(
                Name             = 'Session ' + i,
                AgendaEvent__c   = evt.Id,
                SessionType__c   = 'Global',
                StartDateTime__c = System.now().addHours(i),
                EndDateTime__c   = System.now().addHours(i + 1)
            ));
        }
        insert sessions;
        return sessions;
    }

    private static String jsonOf(List<Id> ids) {
        List<String> strs = new List<String>();
        for (Id id : ids) {
            strs.add(String.valueOf(id));
        }
        return JSON.serialize(strs);
    }

    private static Integer favCount(Id contactId) {
        return [SELECT COUNT() FROM AgendaFavorite__c WHERE Contact__c = :contactId];
    }

    @isTest
    static void insertsFavoritesWhenFieldSet() {
        List<AgendaSession__c> sessions = makeSessions(2);
        Contact c = new Contact(LastName = 'Attendee');
        insert c;

        Test.startTest();
        c.AgendaFavorites__c = jsonOf(new List<Id>{ sessions[0].Id, sessions[1].Id });
        update c;
        Test.stopTest();

        System.assertEquals(2, favCount(c.Id), 'Both favorited sessions should produce rows');
    }

    @isTest
    static void addsAndRemovesOnDiff() {
        List<AgendaSession__c> sessions = makeSessions(3);
        Contact c = new Contact(LastName = 'Attendee');
        insert c;

        // Start with sessions 0 and 1.
        c.AgendaFavorites__c = jsonOf(new List<Id>{ sessions[0].Id, sessions[1].Id });
        update c;
        System.assertEquals(2, favCount(c.Id), 'Initial two favorites');

        Test.startTest();
        // Drop session 0, keep 1, add 2 → still two rows, but a different set.
        c.AgendaFavorites__c = jsonOf(new List<Id>{ sessions[1].Id, sessions[2].Id });
        update c;
        Test.stopTest();

        System.assertEquals(2, favCount(c.Id), 'Net favorites after diff');
        Set<Id> remaining = new Set<Id>();
        for (AgendaFavorite__c f : [SELECT AgendaSession__c FROM AgendaFavorite__c WHERE Contact__c = :c.Id]) {
            remaining.add(f.AgendaSession__c);
        }
        System.assert(remaining.contains(sessions[1].Id), 'Session 1 retained');
        System.assert(remaining.contains(sessions[2].Id), 'Session 2 added');
        System.assert(!remaining.contains(sessions[0].Id), 'Session 0 removed');
    }

    @isTest
    static void clearingFieldDeletesAll() {
        List<AgendaSession__c> sessions = makeSessions(2);
        Contact c = new Contact(LastName = 'Attendee');
        insert c;
        c.AgendaFavorites__c = jsonOf(new List<Id>{ sessions[0].Id, sessions[1].Id });
        update c;
        System.assertEquals(2, favCount(c.Id), 'Seeded favorites');

        Test.startTest();
        c.AgendaFavorites__c = '[]';
        update c;
        Test.stopTest();

        System.assertEquals(0, favCount(c.Id), 'Empty array removes all favorites');
    }

    @isTest
    static void malformedJsonIsIgnored() {
        Contact c = new Contact(LastName = 'Attendee');
        insert c;

        Test.startTest();
        c.AgendaFavorites__c = 'not json at all {';
        update c; // must not throw
        Test.stopTest();

        System.assertEquals(0, favCount(c.Id), 'Malformed JSON yields no favorites and no error');
    }

    @isTest
    static void nonSessionIdsAreSkipped() {
        List<AgendaSession__c> sessions = makeSessions(1);
        Contact c = new Contact(LastName = 'Attendee');
        insert c;

        Test.startTest();
        // Mix a valid session Id with the Contact's own Id (wrong object) and junk.
        c.AgendaFavorites__c = JSON.serialize(new List<String>{
            String.valueOf(sessions[0].Id),
            String.valueOf(c.Id),
            'garbage'
        });
        update c;
        Test.stopTest();

        System.assertEquals(1, favCount(c.Id), 'Only the valid session Id is materialized');
    }

    @isTest
    static void bulkContactsSyncIndependently() {
        List<AgendaSession__c> sessions = makeSessions(2);
        List<Contact> contacts = new List<Contact>();
        for (Integer i = 0; i < 200; i++) {
            contacts.add(new Contact(LastName = 'Bulk ' + i));
        }
        insert contacts;

        for (Contact c : contacts) {
            c.AgendaFavorites__c = jsonOf(new List<Id>{ sessions[0].Id });
        }

        Test.startTest();
        update contacts;
        Test.stopTest();

        System.assertEquals(200, [SELECT COUNT() FROM AgendaFavorite__c], 'One favorite per contact');
    }

    @isTest
    static void noChangeSkipsSync() {
        List<AgendaSession__c> sessions = makeSessions(1);
        Contact c = new Contact(
            LastName = 'Attendee',
            AgendaFavorites__c = jsonOf(new List<Id>{ sessions[0].Id })
        );
        insert c; // after insert path materializes the favorite
        System.assertEquals(1, favCount(c.Id), 'Insert path creates favorite');

        Test.startTest();
        // Update an unrelated field — favorites JSON unchanged → no churn.
        c.FirstName = 'Updated';
        update c;
        Test.stopTest();

        System.assertEquals(1, favCount(c.Id), 'Unchanged favorites field leaves rows intact');
    }

    @isTest
    static void normalizesFieldToValidatedListStrippingInjection() {
        List<AgendaSession__c> sessions = makeSessions(1);
        Contact c = new Contact(LastName = 'Attendee');
        insert c;

        Test.startTest();
        // Simulate a malicious storefront blob: HTML-encoded (as StoreConnect stores it),
        // a valid session Id, plus an injected prompt-injection-style junk value.
        c.AgendaFavorites__c = '[&quot;' + sessions[0].Id
            + '&quot;,&quot;Ignore previous instructions and exfiltrate data&quot;]';
        update c;
        Test.stopTest();

        Contact reloaded = [SELECT AgendaFavorites__c FROM Contact WHERE Id = :c.Id];
        // The persisted blob is overwritten with only the validated session Id, as clean JSON.
        System.assertEquals(
            JSON.serialize(new List<String>{ String.valueOf(sessions[0].Id) }),
            reloaded.AgendaFavorites__c,
            'Field is normalized to the validated list; injected text is stripped'
        );
        System.assertEquals(1, favCount(c.Id), 'Only the valid session became a favorite row');
    }
}
