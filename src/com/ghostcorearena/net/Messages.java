package com.ghostcorearena.net;

import java.util.ArrayList;
import java.util.List;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import com.ghostcorearena.rules.Officer;
import com.ghostcorearena.rules.RunShip;

/** What the server answers: the game's side of its Messages.kt. */
public final class Messages {
    private Messages() {}

    /** @param rank 0 until a Run has counted for the Rating */
    public record Profile(String name, int rating, int ratedRuns, int rank) {
        static Profile of(JSONObject j) throws JSONException {
            return new Profile(j.getString("name"), j.getInt("rating"), j.getInt("ratedRuns"), j.optInt("rank"));
        }
    }

    public record NewPlayer(String token, Profile player) {
        static NewPlayer of(JSONObject j) throws JSONException {
            return new NewPlayer(j.getString("token"), Profile.of(j.getJSONObject("player")));
        }
    }

    /** One of the player's Ghost Fleets beat someone. */
    public record GhostWin(String beaten, int cycle, int credits) {}

    /** @param total only grows: each save remembers how much of it was collected */
    public record Earnings(long total, List<GhostWin> recent) {
        public static Earnings of(JSONObject j) throws JSONException {
            List<GhostWin> recent = new ArrayList<>();
            JSONArray a = j.getJSONArray("recent");
            for (int i = 0; i < a.length(); i++) {
                JSONObject w = a.getJSONObject(i);
                recent.add(new GhostWin(w.getString("beaten"), w.getInt("cycle"), w.getInt("credits")));
            }
            return new Earnings(j.getLong("total"), recent);
        }

        public JSONObject toJson() throws JSONException {
            JSONArray a = new JSONArray();
            for (GhostWin w : recent) {
                a.put(new JSONObject().put("beaten", w.beaten).put("cycle", w.cycle).put("credits", w.credits));
            }
            return new JSONObject().put("total", total).put("recent", a);
        }
    }

    public record LadderRow(int rank, String name, int rating, int ratedRuns) {}

    public record Ladder(List<LadderRow> top, Profile me) {
        static Ladder of(JSONObject j) throws JSONException {
            List<LadderRow> top = new ArrayList<>();
            JSONArray a = j.getJSONArray("top");
            for (int i = 0; i < a.length(); i++) {
                JSONObject r = a.getJSONObject(i);
                top.add(new LadderRow(r.getInt("rank"), r.getString("name"), r.getInt("rating"), r.getInt("ratedRuns")));
            }
            return new Ladder(top, Profile.of(j.getJSONObject("me")));
        }
    }

    /**
     * A Run as the server knows it.
     *
     * @param ratingChange null until the Run has counted, and for good when it does not count
     */
    public record RunStatus(String id, boolean rated, int wins, int losses, int rating, Integer ratingChange) {
        static RunStatus of(JSONObject j) throws JSONException {
            return new RunStatus(j.getString("id"), j.getBoolean("rated"), j.getInt("wins"), j.getInt("losses"),
                    j.getInt("rating"), j.has("ratingChange") ? (Integer) j.getInt("ratingChange") : null);
        }
    }

    /** Another player's fleet. Ships are numbered from 1, and {@code flagship} is one of these numbers. */
    public record Ghost(String name, int rating, String factionId, ArrayList<RunShip> ships, int flagship) {
        static Ghost of(JSONObject j) throws JSONException {
            JSONObject fleet = j.getJSONObject("fleet");
            JSONArray a = fleet.getJSONArray("ships");
            ArrayList<RunShip> ships = new ArrayList<>();
            for (int i = 0; i < a.length(); i++) {
                JSONObject s = a.getJSONObject(i);
                RunShip ship = new RunShip();
                ship.uid = i + 1;
                ship.hullId = s.getString("hull");
                ship.stars = s.getInt("stars");
                ship.active = true;
                if (s.has("officer")) ship.officer = officer(s.getJSONObject("officer"));
                ships.add(ship);
            }
            return new Ghost(j.getString("name"), j.getInt("rating"), j.getString("faction"), ships,
                    fleet.getInt("flagship") + 1);
        }

        private static Officer officer(JSONObject j) throws JSONException {
            Officer o = new Officer();
            o.personality = j.getString("personality");
            o.level = j.getInt("level");
            JSONArray skills = j.getJSONArray("skills");
            for (int i = 0; i < skills.length(); i++) o.skills.add(skills.getString(i));
            return o;
        }
    }

    /**
     * One fight of a Run.
     *
     * @param ghost    null when the game must build a Bot Fleet
     * @param won      null until the fight is decided; the first result the server got is final
     * @param problems why the server refused the fleet, if it did
     */
    public record FightStatus(Ghost ghost, int attempts, Boolean won, List<String> problems, RunStatus run) {
        static FightStatus of(JSONObject j) throws JSONException {
            List<String> problems = new ArrayList<>();
            JSONArray a = j.getJSONArray("problems");
            for (int i = 0; i < a.length(); i++) problems.add(a.getString(i));
            return new FightStatus(j.has("ghost") ? Ghost.of(j.getJSONObject("ghost")) : null, j.getInt("attempts"),
                    j.has("won") ? (Boolean) j.getBoolean("won") : null, problems, RunStatus.of(j.getJSONObject("run")));
        }
    }
}
