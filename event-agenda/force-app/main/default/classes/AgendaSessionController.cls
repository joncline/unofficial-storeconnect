/**
 * @description Thin Apex controller for the Agenda Builder LWC components.
 *              All business logic delegated to AgendaSessionService.
 *              Uses `with sharing` to respect org-wide sharing rules.
 * @author      KD
 * @date        2026-03-18
 */
public with sharing class AgendaSessionController {

    /**
     * @description Returns the complete event payload for the root agendaBuilder component.
     *              Cacheable — results are cached at the wire service level.
     * @param  eventId    Id of the AgendaEvent__c to load
     * @param  showPast   When true, past sessions are included in the payload
     * @return            EventPayload containing event, locations, sessions, favorites, tracks
     */
    @AuraEnabled(cacheable=true)
    public static AgendaWrapper.EventPayload getEventData(Id eventId, Boolean showPast) {
        try {
            return AgendaSessionService.buildEventPayload(eventId, showPast, UserInfo.getUserId());
        } catch (Exception e) {
            throw new AuraHandledException(e.getMessage());
        }
    }

    /**
     * @description Returns the full speaker profile for the speaker modal.
     *              Cacheable — speaker bios rarely change during a session.
     * @param  speakerId  Id of the AgendaSpeaker__c to load
     * @return            SpeakerDTO with all profile fields
     */
    @AuraEnabled(cacheable=true)
    public static AgendaWrapper.SpeakerDTO getSpeakerDetail(Id speakerId) {
        try {
            return AgendaSessionService.getSpeakerDetail(speakerId);
        } catch (Exception e) {
            throw new AuraHandledException(e.getMessage());
        }
    }

    /**
     * @description Returns the set of session Ids favorited by the current user.
     *              Cacheable — refreshed after add/remove operations via refreshApex.
     * @param  eventId  Id of the AgendaEvent__c
     * @return          List of favorited AgendaSession__c Ids for the current user
     */
    @AuraEnabled(cacheable=true)
    public static List<Id> getUserFavoriteSessionIds(Id eventId) {
        try {
            return new List<Id>(AgendaSessionService.getFavoriteSessionIds(eventId, UserInfo.getUserId()));
        } catch (Exception e) {
            throw new AuraHandledException(e.getMessage());
        }
    }

    /**
     * @description Creates a favorite record for the current user and the given session.
     *              Not cacheable — mutates data.
     * @param  sessionId  Id of the AgendaSession__c to favorite
     * @return            Id of the new or existing AgendaFavorite__c record
     */
    @AuraEnabled
    public static Id addFavorite(Id sessionId) {
        try {
            return AgendaSessionService.createFavorite(sessionId, UserInfo.getUserId());
        } catch (Exception e) {
            throw new AuraHandledException(e.getMessage());
        }
    }

    /**
     * @description Removes the favorite record for the current user and the given session.
     *              Not cacheable — mutates data.
     * @param  sessionId  Id of the AgendaSession__c to unfavorite
     */
    @AuraEnabled
    public static void removeFavorite(Id sessionId) {
        try {
            AgendaSessionService.deleteFavorite(sessionId, UserInfo.getUserId());
        } catch (Exception e) {
            throw new AuraHandledException(e.getMessage());
        }
    }

    /**
     * @description Returns only the sessions the current user has favorited.
     *              Cacheable — used by the personal agenda (agendaMyAgenda).
     * @param  eventId  Id of the AgendaEvent__c
     * @return          List of SessionDTO for the user's personal agenda
     */
    @AuraEnabled(cacheable=true)
    public static List<AgendaWrapper.SessionDTO> getPersonalAgenda(Id eventId) {
        try {
            return AgendaSessionService.getPersonalAgendaSessions(eventId, UserInfo.getUserId());
        } catch (Exception e) {
            throw new AuraHandledException(e.getMessage());
        }
    }
}
