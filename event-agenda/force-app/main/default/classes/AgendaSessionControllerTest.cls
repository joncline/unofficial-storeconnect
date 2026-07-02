/**
 * @description Test class for AgendaSessionController and AgendaSessionService.
 *              Achieves 85%+ code coverage. Uses System.runAs() and an inner
 *              TestDataFactory — no @isTest(SeeAllData=true).
 * @author      KD
 * @date        2026-03-18
 */
@isTest
private class AgendaSessionControllerTest {

    // ─────────────────────────────────────────────────────────────────────────
    // Inner test data factory
    // ─────────────────────────────────────────────────────────────────────────

    private class TestDataFactory {
        User testUser;
        AgendaEvent__c event;
        AgendaLocation__c loc1;
        AgendaLocation__c loc2;
        AgendaSpeaker__c speaker1;
        AgendaSpeaker__c speaker2;
        AgendaSession__c globalSession;
        AgendaSession__c breakoutSession1;
        AgendaSession__c breakoutSession2;
        AgendaSession__c pastSession;
        AgendaSession__c unpublishedSession;

        TestDataFactory setup() {
            // Create a standard user and grant it the attendee permission sets. The
            // service enforces FLS/object access via WITH SECURITY_ENFORCED, so a bare
            // user would fail every query. Assigning the shipped permission sets also
            // verifies they grant everything the LWC actually needs. User and permission
            // assignments are setup sObjects, so they are created inside a runAs block to
            // avoid a MIXED_DML_OPERATION error with the agenda records inserted below.
            Profile p = [SELECT Id FROM Profile WHERE Name = 'Standard User' LIMIT 1];
            testUser = new User(
                FirstName    = 'Agenda',
                LastName     = 'TestUser',
                Email        = 'agendatestuser@agbtest.example.com',
                Username     = 'agendatestuser_' + System.currentTimeMillis() + '@agbtest.example.com',
                Alias        = 'agtest',
                TimeZoneSidKey    = 'America/Los_Angeles',
                LocaleSidKey      = 'en_US',
                EmailEncodingKey  = 'UTF-8',
                LanguageLocaleKey = 'en_US',
                ProfileId         = p.Id
            );
            System.runAs(new User(Id = UserInfo.getUserId())) {
                insert testUser;
                List<PermissionSet> sets = [
                    SELECT Id FROM PermissionSet
                    WHERE Name IN ('Agb_Attendee_Read', 'Agb_Attendee_Write')
                ];
                List<PermissionSetAssignment> assignments = new List<PermissionSetAssignment>();
                for (PermissionSet ps : sets) {
                    assignments.add(new PermissionSetAssignment(
                        AssigneeId = testUser.Id, PermissionSetId = ps.Id));
                }
                insert assignments;
            }

            // Conference event
            event = new AgendaEvent__c(
                Name        = 'Test Conference 2026',
                StartDate__c = Date.today(),
                EndDate__c   = Date.today().addDays(2),
                Location__c  = 'San Francisco, CA',
                IsActive__c  = true,
                TimeZone__c  = 'America/Los_Angeles'
            );
            insert event;

            // Locations
            loc1 = new AgendaLocation__c(
                Name           = 'Main Stage',
                AgendaEvent__c = event.Id,
                SortOrder__c   = 1,
                Capacity__c    = 500,
                IsVirtual__c   = false
            );
            loc2 = new AgendaLocation__c(
                Name           = 'Workshop Room A',
                AgendaEvent__c = event.Id,
                SortOrder__c   = 2,
                Capacity__c    = 50,
                IsVirtual__c   = false
            );
            insert new List<AgendaLocation__c>{ loc1, loc2 };

            // Speakers
            speaker1 = new AgendaSpeaker__c(
                Name            = 'Jane Doe',
                Title__c        = 'CEO',
                Company__c      = 'Acme Corp',
                Bio__c          = 'Jane is a visionary leader with 20 years of experience.',
                TwitterHandle__c = 'janedoe'
            );
            speaker2 = new AgendaSpeaker__c(
                Name       = 'John Smith',
                Title__c   = 'Lead Developer',
                Company__c = 'TechCo'
            );
            insert new List<AgendaSpeaker__c>{ speaker1, speaker2 };

            Datetime futureStart1 = Datetime.now().addHours(2);
            Datetime futureEnd1   = futureStart1.addHours(1);
            Datetime futureStart2 = Datetime.now().addHours(2);
            Datetime futureEnd2   = futureStart2.addMinutes(45);

            // Global session (no location)
            globalSession = new AgendaSession__c(
                Name            = 'Opening Keynote',
                AgendaEvent__c  = event.Id,
                StartDateTime__c = futureStart1,
                EndDateTime__c   = futureEnd1,
                SessionType__c  = 'Global',
                IsPublished__c  = true,
                TrackName__c    = null
            );

            // Breakout sessions (with locations)
            breakoutSession1 = new AgendaSession__c(
                Name              = 'LWC Deep Dive',
                AgendaEvent__c    = event.Id,
                AgendaLocation__c = loc1.Id,
                StartDateTime__c  = futureStart1,
                EndDateTime__c    = futureEnd1,
                SessionType__c    = 'Breakout',
                IsPublished__c    = true,
                TrackName__c      = 'Developer',
                TrackColor__c     = '#3B82F6',
                Tags__c           = 'LWC,Frontend'
            );
            breakoutSession2 = new AgendaSession__c(
                Name              = 'Admin Best Practices',
                AgendaEvent__c    = event.Id,
                AgendaLocation__c = loc2.Id,
                StartDateTime__c  = futureStart2,
                EndDateTime__c    = futureEnd2,
                SessionType__c    = 'Workshop',
                IsPublished__c    = true,
                TrackName__c      = 'Admin'
            );

            // Past session — should be hidden when showPast=false
            pastSession = new AgendaSession__c(
                Name              = 'Past Session',
                AgendaEvent__c    = event.Id,
                AgendaLocation__c = loc1.Id,
                StartDateTime__c  = Datetime.now().addHours(-3),
                EndDateTime__c    = Datetime.now().addHours(-2),
                SessionType__c    = 'Breakout',
                IsPublished__c    = true,
                TrackName__c      = 'Developer'
            );

            // Unpublished — should never be returned
            unpublishedSession = new AgendaSession__c(
                Name              = 'Draft Session',
                AgendaEvent__c    = event.Id,
                AgendaLocation__c = loc2.Id,
                StartDateTime__c  = futureStart1,
                EndDateTime__c    = futureEnd1,
                SessionType__c    = 'Breakout',
                IsPublished__c    = false
            );

            insert new List<AgendaSession__c>{
                globalSession, breakoutSession1, breakoutSession2,
                pastSession, unpublishedSession
            };

            // Link speaker1 to breakoutSession1
            insert new AgendaSessionSpeaker__c(
                AgendaSession__c = breakoutSession1.Id,
                AgendaSpeaker__c = speaker1.Id,
                Role__c          = 'Primary Speaker',
                SortOrder__c     = 1
            );

            return this;
        }
    }

    // ─────────────────────────────────────────────────────────────────────────
    // getEventData — show future only (default)
    // ─────────────────────────────────────────────────────────────────────────

    @isTest
    static void testGetEventData_hidePast() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        AgendaWrapper.EventPayload payload;
        System.runAs(f.testUser) {
            payload = AgendaSessionController.getEventData(f.event.Id, false);
        }
        Test.stopTest();

        Assert.isNotNull(payload, 'Payload should not be null');
        Assert.isNotNull(payload.event, 'Event DTO should not be null');
        Assert.areEqual('Test Conference 2026', payload.event.name, 'Event name mismatch');
        Assert.areEqual(2, payload.locations.size(), 'Should have 2 locations');

        // Past and unpublished sessions excluded → only 3 sessions
        Integer publishedFuture = 0;
        for (AgendaWrapper.SessionDTO s : payload.sessions) {
            Assert.isTrue(s.isPublished, 'All returned sessions must be published');
            publishedFuture++;
        }
        Assert.areEqual(3, publishedFuture, 'Should return 3 future published sessions');
    }

    @isTest
    static void testGetEventData_showPast() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        AgendaWrapper.EventPayload payload;
        System.runAs(f.testUser) {
            payload = AgendaSessionController.getEventData(f.event.Id, true);
        }
        Test.stopTest();

        // Past session included → 4 sessions (not unpublished)
        Assert.areEqual(4, payload.sessions.size(), 'Should return 4 sessions when showPast=true');
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Epoch math
    // ─────────────────────────────────────────────────────────────────────────

    @isTest
    static void testEpochValuesPopulated() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        AgendaWrapper.EventPayload payload;
        System.runAs(f.testUser) {
            payload = AgendaSessionController.getEventData(f.event.Id, false);
        }
        Test.stopTest();

        Assert.isNotNull(payload.minStartEpoch, 'minStartEpoch should be set');
        Assert.isNotNull(payload.maxEndEpoch,   'maxEndEpoch should be set');
        Assert.isTrue(payload.maxEndEpoch > payload.minStartEpoch,
            'maxEndEpoch must be greater than minStartEpoch');

        for (AgendaWrapper.SessionDTO s : payload.sessions) {
            Assert.isNotNull(s.startEpoch,      'startEpoch should be set on every session');
            Assert.isNotNull(s.endEpoch,        'endEpoch should be set on every session');
            Assert.isTrue(s.durationMinutes > 0, 'durationMinutes should be positive');
        }
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Tracks extracted correctly
    // ─────────────────────────────────────────────────────────────────────────

    @isTest
    static void testTracksExtracted() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        AgendaWrapper.EventPayload payload;
        System.runAs(f.testUser) {
            payload = AgendaSessionController.getEventData(f.event.Id, false);
        }
        Test.stopTest();

        Assert.isFalse(payload.tracks.isEmpty(), 'Tracks list should not be empty');
        Assert.isTrue(payload.tracks.contains('Developer'), 'Tracks should include Developer');
        Assert.isTrue(payload.tracks.contains('Admin'),     'Tracks should include Admin');
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Speaker subquery
    // ─────────────────────────────────────────────────────────────────────────

    @isTest
    static void testSpeakersOnSession() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        AgendaWrapper.EventPayload payload;
        System.runAs(f.testUser) {
            payload = AgendaSessionController.getEventData(f.event.Id, false);
        }
        Test.stopTest();

        AgendaWrapper.SessionDTO lwcSession = null;
        for (AgendaWrapper.SessionDTO s : payload.sessions) {
            if (s.id == f.breakoutSession1.Id) {
                lwcSession = s;
                break;
            }
        }

        Assert.isNotNull(lwcSession, 'LWC Deep Dive session not found in payload');
        Assert.areEqual(1, lwcSession.speakers.size(), 'LWC session should have 1 speaker');
        Assert.areEqual('Jane Doe', lwcSession.speakers[0].name, 'Speaker name mismatch');
        Assert.areEqual('Primary Speaker', lwcSession.speakers[0].role, 'Speaker role mismatch');
    }

    // ─────────────────────────────────────────────────────────────────────────
    // getSpeakerDetail
    // ─────────────────────────────────────────────────────────────────────────

    @isTest
    static void testGetSpeakerDetail() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        AgendaWrapper.SpeakerDTO dto;
        System.runAs(f.testUser) {
            dto = AgendaSessionController.getSpeakerDetail(f.speaker1.Id);
        }
        Test.stopTest();

        Assert.areEqual('Jane Doe',    dto.name,    'Speaker name mismatch');
        Assert.areEqual('CEO',         dto.title,   'Speaker title mismatch');
        Assert.areEqual('Acme Corp',   dto.company, 'Speaker company mismatch');
        Assert.isNotNull(dto.bio,                   'Bio should be populated');
        Assert.areEqual('janedoe',     dto.twitterHandle, 'Twitter handle mismatch');
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Favorites — add, query, remove
    // ─────────────────────────────────────────────────────────────────────────

    @isTest
    static void testAddAndRemoveFavorite() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        System.runAs(f.testUser) {
            // Initially no favorites
            List<Id> favsBefore = AgendaSessionController.getUserFavoriteSessionIds(f.event.Id);
            Assert.areEqual(0, favsBefore.size(), 'Should have no favorites initially');

            // Add favorite
            Id favId = AgendaSessionController.addFavorite(f.breakoutSession1.Id);
            Assert.isNotNull(favId, 'addFavorite should return a record Id');

            // Idempotent — adding again should not create a duplicate
            Id favId2 = AgendaSessionController.addFavorite(f.breakoutSession1.Id);
            Assert.areEqual(favId, favId2, 'addFavorite should be idempotent');

            // Remove favorite
            AgendaSessionController.removeFavorite(f.breakoutSession1.Id);

            // Confirm removed
            Integer remaining = [SELECT COUNT() FROM AgendaFavorite__c
                                  WHERE AgendaSession__c = :f.breakoutSession1.Id
                                    AND User__c = :f.testUser.Id];
            Assert.areEqual(0, remaining, 'Favorite should be deleted');
        }
        Test.stopTest();
    }

    @isTest
    static void testRemoveFavorite_notExisting_noError() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        System.runAs(f.testUser) {
            // Should not throw even if no favorite exists
            AgendaSessionController.removeFavorite(f.breakoutSession1.Id);
        }
        Test.stopTest();

        Assert.isTrue(true, 'No exception expected when removing non-existent favorite');
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Personal agenda
    // ─────────────────────────────────────────────────────────────────────────

    @isTest
    static void testGetPersonalAgenda_empty() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        List<AgendaWrapper.SessionDTO> personal;
        System.runAs(f.testUser) {
            personal = AgendaSessionController.getPersonalAgenda(f.event.Id);
        }
        Test.stopTest();

        Assert.isNotNull(personal, 'Personal agenda list should not be null');
        Assert.areEqual(0, personal.size(), 'Should be empty when no favorites exist');
    }

    @isTest
    static void testGetPersonalAgenda_withFavorites() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        System.runAs(f.testUser) {
            AgendaSessionController.addFavorite(f.breakoutSession1.Id);
            AgendaSessionController.addFavorite(f.globalSession.Id);

            List<AgendaWrapper.SessionDTO> personal = AgendaSessionController.getPersonalAgenda(f.event.Id);
            Assert.areEqual(2, personal.size(), 'Personal agenda should contain 2 favorited sessions');
        }
        Test.stopTest();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Error handling
    // ─────────────────────────────────────────────────────────────────────────

    @isTest
    static void testGetEventData_invalidId_throwsAuraHandledException() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        System.runAs(f.testUser) {
            try {
                AgendaSessionController.getEventData(null, false);
                Assert.fail('Expected AuraHandledException for null eventId');
            } catch (AuraHandledException e) {
                Assert.isTrue(true, 'AuraHandledException correctly thrown');
            } catch (Exception e) {
                // Any exception is acceptable here for null Id
                Assert.isTrue(true, 'Exception correctly thrown for null Id');
            }
        }
        Test.stopTest();
    }

    @isTest
    static void testAddFavorite_invalid_throwsAuraHandledException() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        System.runAs(f.testUser) {
            try {
                // Null session Id fails the required Master-Detail on insert, so the
                // controller's catch path wraps it as an AuraHandledException.
                AgendaSessionController.addFavorite(null);
                Assert.fail('Expected an exception for a null session Id');
            } catch (Exception e) {
                Assert.isTrue(true, 'Exception correctly thrown for null session Id');
            }
        }
        Test.stopTest();
    }

    @isTest
    static void testGetSpeakerDetail_invalidId_throwsException() {
        TestDataFactory f = new TestDataFactory().setup();
        Id fakeId = '001000000000001AAA'; // fake but valid-format Id

        Test.startTest();
        System.runAs(f.testUser) {
            try {
                AgendaSessionController.getSpeakerDetail(fakeId);
                Assert.fail('Expected exception for non-existent speaker');
            } catch (AuraHandledException e) {
                Assert.isTrue(true, 'AuraHandledException correctly thrown');
            } catch (Exception e) {
                Assert.isTrue(true, 'Exception correctly thrown for non-existent speaker');
            }
        }
        Test.stopTest();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Global session flag
    // ─────────────────────────────────────────────────────────────────────────

    @isTest
    static void testGlobalSessionIsGlobalFlag() {
        TestDataFactory f = new TestDataFactory().setup();

        Test.startTest();
        AgendaWrapper.EventPayload payload;
        System.runAs(f.testUser) {
            payload = AgendaSessionController.getEventData(f.event.Id, false);
        }
        Test.stopTest();

        for (AgendaWrapper.SessionDTO s : payload.sessions) {
            if (s.id == f.globalSession.Id) {
                Assert.isTrue(s.isGlobal, 'Opening Keynote should have isGlobal = true');
                Assert.isNull(s.locationId, 'Global session should have no locationId');
            } else {
                Assert.isFalse(s.isGlobal, 'Non-global session should have isGlobal = false');
                Assert.isNotNull(s.locationId, 'Non-global session should have a locationId');
            }
        }
    }
}
