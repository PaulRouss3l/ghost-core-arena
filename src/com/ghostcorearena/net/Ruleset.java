package com.ghostcorearena.net;

import java.util.ArrayList;
import java.util.List;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import com.ghostcorearena.rules.PoolShip;
import com.ghostcorearena.rules.Rarity;
import com.ghostcorearena.rules.ShopRules;

/** The server's numbers for one mod set: its Ship Pool and the Shop's rules (ADR 0001). */
public final class Ruleset {
    public final String version;
    public final ShopRules shop;
    public final List<PoolShip> ships;
    private final JSONObject json;

    private Ruleset(String version, ShopRules shop, List<PoolShip> ships, JSONObject json) {
        this.version = version;
        this.shop = shop;
        this.ships = ships;
        this.json = json;
    }

    public static Ruleset of(JSONObject j) throws JSONException {
        List<PoolShip> ships = new ArrayList<>();
        JSONArray hulls = j.getJSONArray("hulls");
        for (int i = 0; i < hulls.length(); i++) {
            JSONObject h = hulls.getJSONObject(i);
            ships.add(new PoolShip(h.getString("id"), h.getString("variant"), Rarity.valueOf(h.getString("rarity")),
                    h.getInt("dp")));
        }
        JSONObject s = j.getJSONObject("shop");
        JSONArray rows = s.getJSONArray("odds");
        int[][] odds = new int[rows.length()][];
        for (int i = 0; i < odds.length; i++) odds[i] = ints(rows.getJSONArray(i));
        ShopRules shop = new ShopRules(s.getInt("income"), s.getInt("carryOver"), s.getInt("rerollCost"),
                s.getInt("benchSize"), s.getInt("xpPerCycle"), s.getInt("xpBought"), s.getInt("xpCost"),
                s.getInt("poolSize"), s.getInt("poolFromFaction"), ints(s.getJSONArray("price")),
                ints(s.getJSONArray("sell")), ints(s.getJSONArray("tierXp")), ints(s.getJSONArray("dpLimit")),
                // Missing in the numbers of older servers.
                s.has("tierIncome") ? ints(s.getJSONArray("tierIncome")) : new int[s.getJSONArray("tierXp").length()],
                ints(s.getJSONArray("offers")), odds);
        return new Ruleset(j.getString("version"), shop, ships, j);
    }

    /** What {@link #of} reads, to keep a copy. */
    public JSONObject toJson() {
        return json;
    }

    private static int[] ints(JSONArray a) throws JSONException {
        int[] n = new int[a.length()];
        for (int i = 0; i < n.length; i++) n[i] = a.getInt(i);
        return n;
    }
}
