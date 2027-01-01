package com.ghostcorearena.online;

import org.json.JSONException;
import org.json.JSONObject;

import com.ghostcorearena.net.Messages.Earnings;
import com.ghostcorearena.util.GCALog;

/** Who the player is for the server, and whether they agreed to play online. One per game install. */
final class Account {
    private final CommonFile file;
    /** False until the player has answered the consent question. */
    private boolean decided;
    /** The player's only proof of identity. Never log it. Null when playing offline. */
    private String token;
    private String name = "";
    /** Day of the last question about Ghost Earnings, and its answer. */
    private long earningsDay;
    private Earnings earnings;

    Account(CommonFile file) {
        this.file = file;
        JSONObject j = file.read();
        if (j == null) return;
        try {
            token = j.has("token") ? j.getString("token") : null;
            name = j.optString("name");
            earningsDay = j.optLong("earningsDay");
            earnings = j.has("earnings") ? Earnings.of(j.getJSONObject("earnings")) : null;
            decided = true;
        } catch (JSONException e) {
            GCALog.warn("Could not read the Arena account: " + e.getMessage());
            // The token is the only part that cannot be had again.
            decided = token != null;
        }
    }

    boolean isDecided() {
        return decided;
    }

    boolean isOnline() {
        return token != null;
    }

    String token() {
        return token;
    }

    String name() {
        return name;
    }

    Earnings earnings(long day) {
        return earningsDay == day ? earnings : null;
    }

    void setEarnings(Earnings earnings, long day) {
        this.earnings = earnings;
        earningsDay = day;
        save();
    }

    void setName(String name) {
        this.name = name;
        save();
    }

    void create(String token, String name) {
        reset(token, name);
        decided = true;
        save();
    }

    void chooseOffline() {
        create(null, "");
    }

    /** As if the player had never come. */
    void forget() {
        reset(null, "");
        decided = false;
        file.delete();
    }

    private void reset(String token, String name) {
        this.token = token;
        this.name = name;
        earnings = null;
        earningsDay = 0;
    }

    private void save() {
        try {
            JSONObject j = new JSONObject().put("name", name).put("earningsDay", earningsDay);
            if (token != null) j.put("token", token);
            if (earnings != null) j.put("earnings", earnings.toJson());
            file.write(j);
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }
}
