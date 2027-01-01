package com.ghostcorearena.net;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Collection;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import javax.net.ssl.SSLParameters;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import com.ghostcorearena.net.Messages.Earnings;
import com.ghostcorearena.net.Messages.FightStatus;
import com.ghostcorearena.net.Messages.Ladder;
import com.ghostcorearena.net.Messages.NewPlayer;
import com.ghostcorearena.net.Messages.Profile;
import com.ghostcorearena.net.Messages.RunStatus;
import com.ghostcorearena.rules.HullFacts;
import com.ghostcorearena.rules.RunShip;

/**
 * The server's calls (see server/README.md). None of them blocks. The answers come on another thread, where the
 * game must not be touched: read them through a {@link Mailbox}. Failures are always {@link ApiError}s.
 */
public final class ArenaApi {
    private static final int SECONDS = 15;
    /** The player is waiting for the battle. */
    private static final int SECONDS_BEFORE_FIGHT = 6;

    private interface Reader<T> {
        T read(JSONObject json) throws JSONException;
    }

    private interface Writer {
        JSONObject write() throws JSONException;
    }

    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .version(HttpClient.Version.HTTP_1_1)
            // Named here because LunaLib changes the default for the whole game.
            .sslParameters(new SSLParameters(null, new String[] {"TLSv1.3", "TLSv1.2"}))
            .build();
    private final String server;
    private final String modVersion;
    private volatile String token;

    /** @param server for example https://example.org, without a final slash */
    public ArenaApi(String server, String modVersion) {
        this.server = server;
        this.modVersion = modVersion;
    }

    /** Who the next calls come from, or null. */
    public void setToken(String token) {
        this.token = token;
    }

    // Player

    public CompletableFuture<NewPlayer> createPlayer(String name) {
        return post("/players", () -> new JSONObject().put("name", name), NewPlayer::of);
    }

    public CompletableFuture<Profile> rename(String name) {
        return send("PATCH", "/players/me", () -> new JSONObject().put("name", name), SECONDS, Profile::of);
    }

    public CompletableFuture<Void> deletePlayer() {
        return send("DELETE", "/players/me", null, SECONDS, j -> null);
    }

    public CompletableFuture<Earnings> earnings() {
        return send("GET", "/players/me/earnings", null, SECONDS, Earnings::of);
    }

    public CompletableFuture<Ladder> ladder() {
        return send("GET", "/ladder", null, SECONDS, Ladder::of);
    }

    // Runs

    public CompletableFuture<Ruleset> submitHulls(String fingerprint, Collection<HullFacts> hulls) {
        return post("/rulesets", () -> {
            JSONArray a = new JSONArray();
            for (HullFacts h : hulls) a.put(hull(h));
            return new JSONObject().put("fingerprint", fingerprint).put("hulls", a);
        }, Ruleset::of);
    }

    private static JSONObject hull(HullFacts h) throws JSONException {
        return new JSONObject().put("id", h.id).put("baseId", h.baseId).put("fleetPoints", h.fleetPoints)
                .put("deployPoints", h.deployPoints).put("rarity", (double) h.rarityColumn).put("ship", h.ship)
                .put("automated", h.automated).put("tags", new JSONArray(h.tags)).put("hints", new JSONArray(h.hints))
                // Only the first one is ever used.
                .put("variants", new JSONArray(h.variants.subList(0, Math.min(1, h.variants.size()))));
    }

    /** @param pool hull ids of the Run Pool */
    public CompletableFuture<RunStatus> startRun(String fingerprint, String rulesetVersion, String factionId,
                                                 String startingHullId, Collection<String> pool) {
        return post("/runs", () -> new JSONObject().put("fingerprint", fingerprint).put("version", rulesetVersion)
                .put("faction", factionId).put("startingHull", startingHullId).put("pool", new JSONArray(pool)),
                RunStatus::of);
    }

    /**
     * @param ships    the active ones only
     * @param flagship uid of one of them
     */
    public CompletableFuture<FightStatus> sendFleet(String runId, int cycle, int tier, List<RunShip> ships,
                                                    int flagship) {
        return post(fight(runId, cycle) + "/fleet", () -> {
            JSONArray a = new JSONArray();
            int lead = 0;
            for (RunShip s : ships) {
                if (s.uid == flagship) lead = a.length();
                JSONObject j = new JSONObject().put("hull", s.hullId).put("stars", s.stars);
                if (s.officer != null) {
                    j.put("officer", new JSONObject().put("personality", s.officer.personality)
                            .put("level", s.officer.level).put("skills", new JSONArray(s.officer.skills)));
                }
                a.put(j);
            }
            return new JSONObject().put("tier", tier)
                    .put("fleet", new JSONObject().put("ships", a).put("flagship", lead));
        }, FightStatus::of);
    }

    /** @param attempt a new random id for each start of the fight */
    public CompletableFuture<FightStatus> startFight(String runId, int cycle, String attempt) {
        return send("POST", fight(runId, cycle) + "/start", () -> new JSONObject().put("attempt", attempt),
                SECONDS_BEFORE_FIGHT, FightStatus::of);
    }

    /**
     * @param bot   the game fought a Bot Fleet, whatever opponent the server had drawn
     * @param stats null when they are not known
     */
    public CompletableFuture<FightStatus> sendResult(String runId, int cycle, boolean won, boolean bot,
                                                     FightStats stats) {
        return post(fight(runId, cycle) + "/result", () -> new JSONObject().put("won", won).put("bot", bot)
                .putOpt("stats", stats == null ? null : stats.toJson()), FightStatus::of);
    }

    public CompletableFuture<Void> reportName(String runId, int cycle) {
        return send("POST", fight(runId, cycle) + "/report", null, SECONDS, j -> null);
    }

    public CompletableFuture<RunStatus> endRun(String runId) {
        return send("POST", "/runs/" + runId + "/end", null, SECONDS, RunStatus::of);
    }

    private static String fight(String runId, int cycle) {
        return "/runs/" + runId + "/cycles/" + cycle;
    }

    // HTTP

    private <T> CompletableFuture<T> post(String path, Writer body, Reader<T> reader) {
        return send("POST", path, body, SECONDS, reader);
    }

    private <T> CompletableFuture<T> send(String method, String path, Writer body, int seconds, Reader<T> reader) {
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create(server + "/v1" + path))
                .timeout(Duration.ofSeconds(seconds))
                .header("User-Agent", "GhostCoreArena")
                .header("X-GCA-Version", modVersion);
        if (token != null) request.header("Authorization", "Bearer " + token);
        if (body == null) {
            request.method(method, HttpRequest.BodyPublishers.noBody());
        } else {
            request.header("Content-Type", "application/json");
            request.method(method, HttpRequest.BodyPublishers.ofString(text(body)));
        }
        return http.sendAsync(request.build(), HttpResponse.BodyHandlers.ofString()).handle((answer, error) -> {
            if (error != null) throw new ApiError(ApiError.OFFLINE, true, String.valueOf(error));
            return read(answer, reader);
        });
    }

    private static String text(Writer body) {
        try {
            return body.write().toString();
        } catch (JSONException e) {
            throw new IllegalArgumentException(e);
        }
    }

    private static <T> T read(HttpResponse<String> answer, Reader<T> reader) {
        int status = answer.statusCode();
        try {
            if (status == 204) return reader.read(null);
            JSONObject json = new JSONObject(answer.body());
            if (status >= 200 && status < 300) return reader.read(json);
            throw new ApiError(json.getString("error"), status >= 500 || status == 429, json.getString("message"));
        } catch (JSONException | IllegalArgumentException e) {
            throw new ApiError(ApiError.BAD_ANSWER, true, "HTTP " + status + ", " + e.getMessage());
        }
    }
}
