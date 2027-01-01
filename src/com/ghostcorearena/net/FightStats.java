package com.ghostcorearena.net;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** What each ship did in a fight: shown to the player, and sent with the result. Saved until it is sent. */
public final class FightStats implements Serializable {
    private static final long serialVersionUID = 1L;

    /** How long the fight lasted, without the pauses. */
    public int seconds;
    /** The time limit decided it. */
    public boolean timeUp;
    /** In the order of each fleet. */
    public ArrayList<Ship> player = new ArrayList<>();
    public ArrayList<Ship> opponent = new ArrayList<>();

    /** Damage to ships only: fighters and missiles shot down do not count. */
    public static final class Damage implements Serializable {
        private static final long serialVersionUID = 1L;

        public double shield;
        public double armor;
        public double hull;
        public double emp;

        /** Without EMP, which does not wear a ship down. */
        public double total() {
            return shield + armor + hull;
        }

        public void add(double shield, double armor, double hull, double emp) {
            this.shield += shield;
            this.armor += armor;
            this.hull += hull;
            this.emp += emp;
        }

        private JSONObject toJson() throws JSONException {
            return new JSONObject().put("shield", whole(shield)).put("armor", whole(armor)).put("hull", whole(hull))
                    .put("emp", whole(emp));
        }
    }

    /** One ship, with its fighters and modules. */
    public static final class Ship implements Serializable {
        private static final long serialVersionUID = 1L;

        public String hullId;
        public int stars;
        public boolean lost;
        public double hitpoints;
        /** The largest single hit it took, before what the hull could still lose. */
        public double hardestHit;
        /** To enemy ships. */
        public Damage dealt = new Damage();
        /** From anyone, friends included. */
        public Damage taken = new Damage();

        private JSONObject toJson() throws JSONException {
            return new JSONObject().put("hull", hullId).put("stars", stars).put("lost", lost)
                    .put("hitpoints", whole(hitpoints)).put("hardestHit", whole(hardestHit))
                    .put("dealt", dealt.toJson()).put("taken", taken.toJson());
        }
    }

    /** What the other fleet took that none of these ships dealt: explosions, collisions, friendly fire. */
    public static double unexplained(List<Ship> dealers, List<Ship> targets) {
        double d = 0;
        for (Ship s : targets) d += s.taken.total();
        for (Ship s : dealers) d -= s.dealt.total();
        return Math.max(0, d);
    }

    JSONObject toJson() throws JSONException {
        return new JSONObject().put("seconds", seconds).put("timeUp", timeUp).put("player", ships(player))
                .put("opponent", ships(opponent));
    }

    private static JSONArray ships(List<Ship> ships) throws JSONException {
        JSONArray a = new JSONArray();
        for (Ship s : ships) a.put(s.toJson());
        return a;
    }

    /** The server reads whole numbers. A mod can deal infinite damage, which JSON cannot hold; the cast limits it. */
    private static int whole(double d) {
        return (int) Math.max(0, d);
    }
}
