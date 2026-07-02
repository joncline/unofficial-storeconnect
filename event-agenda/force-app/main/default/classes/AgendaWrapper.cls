/**
 * @description Pure DTO (Data Transfer Object) classes for the Agenda Builder LWC.
 *              Defines the contract between Apex and Lightning Web Components.
 *              No dependencies — write/deploy before other Apex classes.
 * @author      KD
 * @date        2026-03-18
 */
public without sharing class AgendaWrapper {

    // ─────────────────────────────────────────────────────────────────────────
    // Top-level payload returned to the LWC root component
    // ─────────────────────────────────────────────────────────────────────────

    /**
     * @description Complete event payload containing all data needed to render the agenda grid.
     */
    public class EventPayload {
        @AuraEnabled public AgendaEventDTO event        { get; set; }
        @AuraEnabled public List<LocationDTO> locations { get; set; }
        @AuraEnabled public List<SessionDTO>  sessions  { get; set; }
        @AuraEnabled public List<Id>          userFavoriteIds { get; set; }
        @AuraEnabled public List<String>      tracks    { get; set; }
        /** Epoch milliseconds of the earliest session start — used for CSS grid row math in JS */
        @AuraEnabled public Long              minStartEpoch { get; set; }
        /** Epoch milliseconds of the latest session end */
        @AuraEnabled public Long              maxEndEpoch   { get; set; }

        public EventPayload() {
            this.locations      = new List<LocationDTO>();
            this.sessions       = new List<SessionDTO>();
            this.userFavoriteIds = new List<Id>();
            this.tracks         = new List<String>();
        }
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Individual DTOs
    // ─────────────────────────────────────────────────────────────────────────

    /**
     * @description DTO for AgendaEvent__c — top-level conference container.
     */
    public class AgendaEventDTO {
        @AuraEnabled public Id      id             { get; set; }
        @AuraEnabled public String  name           { get; set; }
        @AuraEnabled public String  description    { get; set; }
        @AuraEnabled public Date    startDate      { get; set; }
        @AuraEnabled public Date    endDate        { get; set; }
        @AuraEnabled public String  location       { get; set; }
        @AuraEnabled public String  bannerImageUrl { get; set; }
        @AuraEnabled public Boolean isActive       { get; set; }
        @AuraEnabled public String  timeZone       { get; set; }
    }

    /**
     * @description DTO for AgendaLocation__c — a room or stage within an event.
     */
    public class LocationDTO {
        @AuraEnabled public Id      id               { get; set; }
        @AuraEnabled public String  name             { get; set; }
        @AuraEnabled public Integer capacity         { get; set; }
        @AuraEnabled public String  description      { get; set; }
        @AuraEnabled public String  floorOrBuilding  { get; set; }
        @AuraEnabled public Integer sortOrder        { get; set; }
        @AuraEnabled public Boolean isVirtual        { get; set; }
        @AuraEnabled public String  streamUrl        { get; set; }
    }

    /**
     * @description DTO for AgendaSession__c — a single session in the agenda grid.
     *              startEpoch/endEpoch are milliseconds since Unix epoch for CSS grid math.
     */
    public class SessionDTO {
        @AuraEnabled public Id             id              { get; set; }
        @AuraEnabled public String         name            { get; set; }
        @AuraEnabled public String         description     { get; set; }
        @AuraEnabled public Id             locationId      { get; set; }
        @AuraEnabled public String         locationName    { get; set; }
        @AuraEnabled public Id             eventId         { get; set; }
        @AuraEnabled public Datetime       startDateTime   { get; set; }
        @AuraEnabled public Datetime       endDateTime     { get; set; }
        /** Unix epoch milliseconds — used by agendaTimeGrid JS for grid row calculations */
        @AuraEnabled public Long           startEpoch      { get; set; }
        /** Unix epoch milliseconds */
        @AuraEnabled public Long           endEpoch        { get; set; }
        @AuraEnabled public Integer        durationMinutes { get; set; }
        @AuraEnabled public String         sessionType     { get; set; }
        @AuraEnabled public String         trackColor      { get; set; }
        @AuraEnabled public String         trackName       { get; set; }
        @AuraEnabled public Integer        capacity        { get; set; }
        @AuraEnabled public Boolean        isPublished     { get; set; }
        @AuraEnabled public String         videoUrl        { get; set; }
        @AuraEnabled public String         slidesUrl       { get; set; }
        @AuraEnabled public String         tags            { get; set; }
        @AuraEnabled public Integer        favoriteCount   { get; set; }
        @AuraEnabled public Boolean        isGlobal        { get; set; }
        @AuraEnabled public List<SpeakerDTO> speakers      { get; set; }

        public SessionDTO() {
            this.speakers = new List<SpeakerDTO>();
        }
    }

    /**
     * @description DTO for AgendaSpeaker__c — speaker profile data.
     */
    public class SpeakerDTO {
        @AuraEnabled public Id     id            { get; set; }
        @AuraEnabled public String name          { get; set; }
        @AuraEnabled public String title         { get; set; }
        @AuraEnabled public String company       { get; set; }
        @AuraEnabled public String bio           { get; set; }
        @AuraEnabled public String photoUrl      { get; set; }
        @AuraEnabled public String email         { get; set; }
        @AuraEnabled public String linkedInUrl   { get; set; }
        @AuraEnabled public String twitterHandle { get; set; }
        @AuraEnabled public String website       { get; set; }
        /** Role from AgendaSessionSpeaker__c junction (Primary Speaker, Moderator, etc.) */
        @AuraEnabled public String role          { get; set; }
        @AuraEnabled public Integer sortOrder    { get; set; }
    }
}
