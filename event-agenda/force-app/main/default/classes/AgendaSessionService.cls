/**
 * @description Service layer for the Agenda Builder app. Contains all SOQL queries
 *              and business logic. Called only by AgendaSessionController.
 *              Uses `with sharing` to respect org-wide sharing rules.
 * @author      KD
 * @date        2026-03-18
 */
public with sharing class AgendaSessionService {

    // ─────────────────────────────────────────────────────────────────────────
    // Public entry points
    // ─────────────────────────────────────────────────────────────────────────

    /**
     * @description Builds the complete event payload for the agendaBuilder LWC root component.
     * @param  eventId   Id of the AgendaEvent__c to load
     * @param  showPast  When false, sessions whose EndDateTime__c is in the past are excluded
     * @param  userId    Running user Id — used to populate userFavoriteIds
     * @return           Fully populated EventPayload DTO
     * @example
     *   AgendaWrapper.EventPayload payload = AgendaSessionService.buildEventPayload(eventId, false, UserInfo.getUserId());
     */
    public static AgendaWrapper.EventPayload buildEventPayload(Id eventId, Boolean showPast, Id userId) {
        AgendaWrapper.EventPayload payload = new AgendaWrapper.EventPayload();

        payload.event     = fetchEvent(eventId);
        payload.locations = fetchLocations(eventId);
        payload.sessions  = fetchSessions(eventId, showPast);
        payload.userFavoriteIds = new List<Id>(getFavoriteSessionIds(eventId, userId));
        payload.tracks    = extractTracks(payload.sessions);

        if (!payload.sessions.isEmpty()) {
            Long minEpoch = payload.sessions[0].startEpoch;
            Long maxEpoch = payload.sessions[0].endEpoch;
            for (AgendaWrapper.SessionDTO s : payload.sessions) {
                if (s.startEpoch < minEpoch) minEpoch = s.startEpoch;
                if (s.endEpoch   > maxEpoch) maxEpoch = s.endEpoch;
            }
            payload.minStartEpoch = minEpoch;
            payload.maxEndEpoch   = maxEpoch;
        }

        return payload;
    }

    /**
     * @description Returns the set of session Ids that the given user has favorited within an event.
     * @param  eventId  Id of the AgendaEvent__c
     * @param  userId   The user to look up favorites for
     * @return          Set of AgendaSession__c Ids favorited by this user
     */
    public static Set<Id> getFavoriteSessionIds(Id eventId, Id userId) {
        Set<Id> ids = new Set<Id>();
        for (AgendaFavorite__c fav : [
            SELECT AgendaSession__c
            FROM   AgendaFavorite__c
            WHERE  User__c = :userId
              AND  AgendaSession__r.AgendaEvent__c = :eventId
            WITH SECURITY_ENFORCED
        ]) {
            ids.add(fav.AgendaSession__c);
        }
        return ids;
    }

    /**
     * @description Creates a new favorite record for a session.
     * @param  sessionId  Id of the AgendaSession__c to favorite
     * @param  userId     The user creating the favorite
     * @return            Id of the newly created AgendaFavorite__c
     */
    public static Id createFavorite(Id sessionId, Id userId) {
        // Prevent duplicates — query first
        List<AgendaFavorite__c> existing = [
            SELECT Id
            FROM   AgendaFavorite__c
            WHERE  AgendaSession__c = :sessionId
              AND  User__c = :userId
            WITH SECURITY_ENFORCED
            LIMIT  1
        ];
        if (!existing.isEmpty()) {
            return existing[0].Id;
        }

        AgendaFavorite__c fav = new AgendaFavorite__c(
            AgendaSession__c = sessionId,
            User__c          = userId,
            FavoritedAt__c   = Datetime.now()
        );
        insert fav;
        return fav.Id;
    }

    /**
     * @description Deletes the favorite record for a session/user pair.
     * @param  sessionId  Id of the AgendaSession__c to unfavorite
     * @param  userId     The user removing the favorite
     */
    public static void deleteFavorite(Id sessionId, Id userId) {
        List<AgendaFavorite__c> favs = [
            SELECT Id
            FROM   AgendaFavorite__c
            WHERE  AgendaSession__c = :sessionId
              AND  User__c = :userId
            WITH SECURITY_ENFORCED
            LIMIT  1
        ];
        if (!favs.isEmpty()) {
            delete favs;
        }
    }

    /**
     * @description Returns SessionDTOs for only the sessions a user has favorited.
     * @param  eventId  Id of the AgendaEvent__c
     * @param  userId   The user whose personal agenda to load
     * @return          List of SessionDTO for favorited sessions, ordered by start time
     */
    public static List<AgendaWrapper.SessionDTO> getPersonalAgendaSessions(Id eventId, Id userId) {
        Set<Id> favIds = getFavoriteSessionIds(eventId, userId);
        if (favIds.isEmpty()) {
            return new List<AgendaWrapper.SessionDTO>();
        }
        return fetchSessionsByIds(favIds);
    }

    /**
     * @description Fetches a single speaker's full profile.
     * @param  speakerId  Id of the AgendaSpeaker__c
     * @return            SpeakerDTO with all profile fields populated
     */
    public static AgendaWrapper.SpeakerDTO getSpeakerDetail(Id speakerId) {
        AgendaSpeaker__c spk = [
            SELECT Id, Name, Title__c, Company__c, Bio__c, PhotoUrl__c,
                   Email__c, LinkedInUrl__c, TwitterHandle__c, Website__c
            FROM   AgendaSpeaker__c
            WHERE  Id = :speakerId
            WITH SECURITY_ENFORCED
            LIMIT  1
        ];
        return toSpeakerDTO(spk, null, null);
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Private helpers
    // ─────────────────────────────────────────────────────────────────────────

    private static AgendaWrapper.AgendaEventDTO fetchEvent(Id eventId) {
        AgendaEvent__c ev = [
            SELECT Id, Name, Description__c, StartDate__c, EndDate__c,
                   Location__c, BannerImageUrl__c, IsActive__c, TimeZone__c
            FROM   AgendaEvent__c
            WHERE  Id = :eventId
            WITH SECURITY_ENFORCED
            LIMIT  1
        ];
        AgendaWrapper.AgendaEventDTO dto = new AgendaWrapper.AgendaEventDTO();
        dto.id             = ev.Id;
        dto.name           = ev.Name;
        dto.description    = ev.Description__c;
        dto.startDate      = ev.StartDate__c;
        dto.endDate        = ev.EndDate__c;
        dto.location       = ev.Location__c;
        dto.bannerImageUrl = ev.BannerImageUrl__c;
        dto.isActive       = ev.IsActive__c;
        dto.timeZone       = ev.TimeZone__c;
        return dto;
    }

    private static List<AgendaWrapper.LocationDTO> fetchLocations(Id eventId) {
        List<AgendaWrapper.LocationDTO> result = new List<AgendaWrapper.LocationDTO>();
        for (AgendaLocation__c loc : [
            SELECT Id, Name, Capacity__c, Description__c, FloorOrBuilding__c,
                   SortOrder__c, IsVirtual__c, StreamUrl__c
            FROM   AgendaLocation__c
            WHERE  AgendaEvent__c = :eventId
            WITH SECURITY_ENFORCED
            ORDER BY SortOrder__c ASC NULLS LAST, Name ASC
        ]) {
            AgendaWrapper.LocationDTO dto = new AgendaWrapper.LocationDTO();
            dto.id              = loc.Id;
            dto.name            = loc.Name;
            dto.capacity        = loc.Capacity__c != null ? Integer.valueOf(loc.Capacity__c) : null;
            dto.description     = loc.Description__c;
            dto.floorOrBuilding = loc.FloorOrBuilding__c;
            dto.sortOrder       = loc.SortOrder__c != null ? Integer.valueOf(loc.SortOrder__c) : null;
            dto.isVirtual       = loc.IsVirtual__c;
            dto.streamUrl       = loc.StreamUrl__c;
            result.add(dto);
        }
        return result;
    }

    /**
     * @description Main session query. Includes speaker subquery.
     *              Filters to published sessions; optionally excludes past sessions.
     */
    private static List<AgendaWrapper.SessionDTO> fetchSessions(Id eventId, Boolean showPast) {
        Datetime nowDt = Datetime.now();
        List<AgendaSession__c> sessions;

        if (showPast == true) {
            sessions = [
                SELECT Id, Name, Description__c, AgendaEvent__c,
                       AgendaLocation__c, AgendaLocation__r.Name,
                       StartDateTime__c, EndDateTime__c,
                       SessionType__c, TrackColor__c, TrackName__c,
                       Capacity__c, IsPublished__c, VideoUrl__c, SlidesUrl__c,
                       Tags__c, FavoriteCount__c,
                       (SELECT AgendaSpeaker__c, AgendaSpeaker__r.Name,
                               AgendaSpeaker__r.Title__c, AgendaSpeaker__r.Company__c,
                               AgendaSpeaker__r.Bio__c, AgendaSpeaker__r.PhotoUrl__c,
                               AgendaSpeaker__r.Email__c, AgendaSpeaker__r.LinkedInUrl__c,
                               AgendaSpeaker__r.TwitterHandle__c, AgendaSpeaker__r.Website__c,
                               Role__c, SortOrder__c
                        FROM AgendaSessionSpeakers__r
                        ORDER BY SortOrder__c ASC NULLS LAST)
                FROM AgendaSession__c
                WHERE AgendaEvent__c = :eventId
                  AND IsPublished__c = true
                WITH SECURITY_ENFORCED
                ORDER BY StartDateTime__c ASC, AgendaLocation__r.SortOrder__c ASC NULLS LAST
            ];
        } else {
            sessions = [
                SELECT Id, Name, Description__c, AgendaEvent__c,
                       AgendaLocation__c, AgendaLocation__r.Name,
                       StartDateTime__c, EndDateTime__c,
                       SessionType__c, TrackColor__c, TrackName__c,
                       Capacity__c, IsPublished__c, VideoUrl__c, SlidesUrl__c,
                       Tags__c, FavoriteCount__c,
                       (SELECT AgendaSpeaker__c, AgendaSpeaker__r.Name,
                               AgendaSpeaker__r.Title__c, AgendaSpeaker__r.Company__c,
                               AgendaSpeaker__r.Bio__c, AgendaSpeaker__r.PhotoUrl__c,
                               AgendaSpeaker__r.Email__c, AgendaSpeaker__r.LinkedInUrl__c,
                               AgendaSpeaker__r.TwitterHandle__c, AgendaSpeaker__r.Website__c,
                               Role__c, SortOrder__c
                        FROM AgendaSessionSpeakers__r
                        ORDER BY SortOrder__c ASC NULLS LAST)
                FROM AgendaSession__c
                WHERE AgendaEvent__c = :eventId
                  AND IsPublished__c = true
                  AND EndDateTime__c >= :nowDt
                WITH SECURITY_ENFORCED
                ORDER BY StartDateTime__c ASC, AgendaLocation__r.SortOrder__c ASC NULLS LAST
            ];
        }

        return toSessionDTOs(sessions);
    }

    private static List<AgendaWrapper.SessionDTO> fetchSessionsByIds(Set<Id> sessionIds) {
        List<AgendaSession__c> sessions = [
            SELECT Id, Name, Description__c, AgendaEvent__c,
                   AgendaLocation__c, AgendaLocation__r.Name,
                   StartDateTime__c, EndDateTime__c,
                   SessionType__c, TrackColor__c, TrackName__c,
                   Capacity__c, IsPublished__c, VideoUrl__c, SlidesUrl__c,
                   Tags__c, FavoriteCount__c,
                   (SELECT AgendaSpeaker__c, AgendaSpeaker__r.Name,
                           AgendaSpeaker__r.Title__c, AgendaSpeaker__r.Company__c,
                           AgendaSpeaker__r.Bio__c, AgendaSpeaker__r.PhotoUrl__c,
                           AgendaSpeaker__r.Email__c, AgendaSpeaker__r.LinkedInUrl__c,
                           AgendaSpeaker__r.TwitterHandle__c, AgendaSpeaker__r.Website__c,
                           Role__c, SortOrder__c
                    FROM AgendaSessionSpeakers__r
                    ORDER BY SortOrder__c ASC NULLS LAST)
            FROM AgendaSession__c
            WHERE Id IN :sessionIds
            WITH SECURITY_ENFORCED
            ORDER BY StartDateTime__c ASC
        ];
        return toSessionDTOs(sessions);
    }

    private static List<AgendaWrapper.SessionDTO> toSessionDTOs(List<AgendaSession__c> sessions) {
        List<AgendaWrapper.SessionDTO> result = new List<AgendaWrapper.SessionDTO>();
        for (AgendaSession__c s : sessions) {
            AgendaWrapper.SessionDTO dto = new AgendaWrapper.SessionDTO();
            dto.id              = s.Id;
            dto.name            = s.Name;
            dto.description     = s.Description__c;
            dto.locationId      = s.AgendaLocation__c;
            dto.locationName    = s.AgendaLocation__r != null ? s.AgendaLocation__r.Name : null;
            dto.eventId         = s.AgendaEvent__c;
            dto.startDateTime   = s.StartDateTime__c;
            dto.endDateTime     = s.EndDateTime__c;
            // Epoch math: Datetime.getTime() returns ms since epoch
            dto.startEpoch      = s.StartDateTime__c != null ? s.StartDateTime__c.getTime() : null;
            dto.endEpoch        = s.EndDateTime__c   != null ? s.EndDateTime__c.getTime()   : null;
            dto.durationMinutes = (s.StartDateTime__c != null && s.EndDateTime__c != null)
                ? Integer.valueOf((s.EndDateTime__c.getTime() - s.StartDateTime__c.getTime()) / 60000)
                : 0;
            dto.sessionType     = s.SessionType__c;
            dto.trackColor      = s.TrackColor__c;
            dto.trackName       = s.TrackName__c;
            dto.capacity        = s.Capacity__c != null ? Integer.valueOf(s.Capacity__c) : null;
            dto.isPublished     = s.IsPublished__c;
            dto.videoUrl        = s.VideoUrl__c;
            dto.slidesUrl       = s.SlidesUrl__c;
            dto.tags            = s.Tags__c;
            dto.favoriteCount   = s.FavoriteCount__c != null ? Integer.valueOf(s.FavoriteCount__c) : 0;
            dto.isGlobal        = s.SessionType__c == 'Global';

            if (s.AgendaSessionSpeakers__r != null) {
                for (AgendaSessionSpeaker__c jxn : s.AgendaSessionSpeakers__r) {
                    dto.speakers.add(toSpeakerDTO(jxn.AgendaSpeaker__r, jxn.Role__c,
                        jxn.SortOrder__c != null ? Integer.valueOf(jxn.SortOrder__c) : null));
                }
            }

            result.add(dto);
        }
        return result;
    }

    private static AgendaWrapper.SpeakerDTO toSpeakerDTO(AgendaSpeaker__c spk, String role, Integer sortOrder) {
        AgendaWrapper.SpeakerDTO dto = new AgendaWrapper.SpeakerDTO();
        dto.id            = spk.Id;
        dto.name          = spk.Name;
        dto.title         = spk.Title__c;
        dto.company       = spk.Company__c;
        dto.bio           = spk.Bio__c;
        dto.photoUrl      = spk.PhotoUrl__c;
        dto.email         = spk.Email__c;
        dto.linkedInUrl   = spk.LinkedInUrl__c;
        dto.twitterHandle = spk.TwitterHandle__c;
        dto.website       = spk.Website__c;
        dto.role          = role;
        dto.sortOrder     = sortOrder;
        return dto;
    }

    private static List<String> extractTracks(List<AgendaWrapper.SessionDTO> sessions) {
        Set<String> trackSet = new Set<String>();
        for (AgendaWrapper.SessionDTO s : sessions) {
            if (String.isNotBlank(s.trackName)) {
                trackSet.add(s.trackName);
            }
        }
        List<String> tracks = new List<String>(trackSet);
        tracks.sort();
        return tracks;
    }
}
