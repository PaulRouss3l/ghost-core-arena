package com.ghostcorearena.online;

import java.io.IOException;

import org.json.JSONException;
import org.json.JSONObject;

import com.fs.starfarer.api.Global;
import com.ghostcorearena.util.GCALog;

/** A JSON file of the game's common folder, which all saves share and the player may delete at any time. */
final class CommonFile {
    private final String name;

    CommonFile(String name) {
        this.name = name;
    }

    /** What the file holds, or null when it is missing or unreadable. */
    JSONObject read() {
        if (!Global.getSettings().fileExistsInCommon(name)) return null;
        try {
            return new JSONObject(Global.getSettings().readTextFileFromCommon(name));
        } catch (IOException | JSONException e) {
            GCALog.warn("Could not read " + name + ": " + e.getMessage());
            return null;
        }
    }

    void write(JSONObject json) {
        try {
            Global.getSettings().writeTextFileToCommon(name, json.toString());
        } catch (IOException e) {
            GCALog.error("Could not write " + name, e);
        }
    }

    void delete() {
        if (Global.getSettings().fileExistsInCommon(name)) Global.getSettings().deleteTextFileFromCommon(name);
    }
}
