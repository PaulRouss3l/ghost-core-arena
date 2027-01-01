package com.ghostcorearena.rules;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/**
 * The Shop, Bench and Merge rules acting on a {@link ShopState}. Each action has a {@code whyNot...} that
 * returns null when it is allowed; the action itself throws when it is not.
 */
public final class Shop {
    public static final int MAX_STARS = 3;
    private static final int COPIES_TO_MERGE = 3;

    private final ShopState state;
    private final ShopRules rules;
    private final ShipPool pool;
    private final Random random;

    public Shop(ShopState state, ShopRules rules, ShipPool pool, Random random) {
        this.state = state;
        this.rules = rules;
        this.pool = pool;
        this.random = random;
    }

    /** A new Run in its first Shop visit. */
    public static Shop start(PoolShip startingShip, ShopRules rules, ShipPool pool, Random random) {
        Shop shop = new Shop(new ShopState(), rules, pool, random);
        shop.state.flagship = shop.add(startingShip.hullId, true).uid;
        shop.nextCycle();
        return shop;
    }

    // Reading

    public ShopState state() {
        return state;
    }

    public int tier() {
        return rules.tierAt(state.xp);
    }

    public int dpLimit() {
        return rules.dpLimit(tier());
    }

    public int activeDp() {
        int dp = 0;
        for (RunShip s : state.ships) if (s.active) dp += dp(s);
        return dp;
    }

    public List<RunShip> active() {
        return ships(true);
    }

    public List<RunShip> bench() {
        return ships(false);
    }

    private List<RunShip> ships(boolean active) {
        List<RunShip> l = new ArrayList<>();
        for (RunShip s : state.ships) if (s.active == active) l.add(s);
        return l;
    }

    public PoolShip info(String hullId) {
        PoolShip p = pool.get(hullId);
        if (p == null) throw new IllegalStateException("Not in the Ship Pool: " + hullId);
        return p;
    }

    /** Owned copies of this hull at this Star Level. */
    public int copies(String hullId, int stars) {
        int n = 0;
        for (RunShip s : state.ships) if (s.stars == stars && s.hullId.equals(hullId)) n++;
        return n;
    }

    public boolean completesMerge(String hullId) {
        return copies(hullId, 1) == COPIES_TO_MERGE - 1;
    }

    public int sellValue(RunShip s) {
        return rules.sellValue(info(s.hullId).rarity, s.stars);
    }

    public int price(Offer o) {
        return rules.price(info(o.hullId).rarity);
    }

    private int dp(RunShip s) {
        return info(s.hullId).dp;
    }

    private boolean fits(int dp) {
        return activeDp() + dp <= dpLimit();
    }

    // Time

    /** Opens the next Cycle's Shop: XP, carry-over, the income of the Tier it gives, and new Offers. Frozen Offers stay. */
    public void nextCycle() {
        requireAllowed(pending());
        state.cycle++;
        if (state.cycle > 1) state.xp += rules.xpPerCycle;
        state.fragments = Math.min(state.fragments, rules.carryOver) + rules.income(tier());
        rollOffers();
    }

    private void rollOffers() {
        int tier = tier();
        int slots = Math.max(rules.offers(tier), state.offers.size());
        for (int i = 0; i < slots; i++) {
            if (i == state.offers.size()) state.offers.add(null);
            Offer old = state.offers.get(i);
            if (old != null && old.frozen) continue;
            Offer o = new Offer();
            o.hullId = pool.pick(rollRarity(tier), random).hullId;
            state.offers.set(i, o);
        }
    }

    private Rarity rollRarity(int tier) {
        int roll = random.nextInt(100);
        for (Rarity r : Rarity.values()) {
            roll -= rules.odds(tier, r);
            if (roll < 0) return r;
        }
        throw new IllegalStateException("Odds do not add up to 100");
    }

    // Offers

    public Refusal whyNotBuy(int slot) {
        if (state.pendingMerge != 0) return Refusal.MERGE_PENDING;
        Offer o = offer(slot);
        if (o == null) return Refusal.NO_OFFER;
        if (price(o) > state.fragments) return Refusal.NO_FRAGMENTS;
        boolean room = fits(info(o.hullId).dp) || bench().size() < rules.benchSize || completesMerge(o.hullId);
        return room ? null : Refusal.NO_ROOM;
    }

    /** Buys an Offer. The ship joins the fleet if the DP Limit allows, else the Bench. May cause a Merge. */
    public void buy(int slot) {
        requireAllowed(whyNotBuy(slot));
        Offer o = offer(slot);
        state.fragments -= price(o);
        state.offers.set(slot, null);
        add(o.hullId, fits(info(o.hullId).dp));
        merge(o.hullId, 1);
    }

    public Refusal whyNotFreeze(int slot) {
        if (state.pendingMerge != 0) return Refusal.MERGE_PENDING;
        return offer(slot) == null ? Refusal.NO_OFFER : null;
    }

    public void setFrozen(int slot, boolean frozen) {
        requireAllowed(whyNotFreeze(slot));
        offer(slot).frozen = frozen;
    }

    public Refusal whyNotReroll() {
        if (state.pendingMerge != 0) return Refusal.MERGE_PENDING;
        return state.fragments < rules.rerollCost ? Refusal.NO_FRAGMENTS : null;
    }

    public void reroll() {
        requireAllowed(whyNotReroll());
        state.fragments -= rules.rerollCost;
        rollOffers();
    }

    public Refusal whyNotBuyXp() {
        if (state.pendingMerge != 0) return Refusal.MERGE_PENDING;
        if (tier() == rules.tiers()) return Refusal.MAX_TIER;
        return state.fragments < rules.xpCost ? Refusal.NO_FRAGMENTS : null;
    }

    public void buyXp() {
        requireAllowed(whyNotBuyXp());
        state.fragments -= rules.xpCost;
        state.xp += rules.xpBought;
    }

    private Offer offer(int slot) {
        return slot < 0 || slot >= state.offers.size() ? null : state.offers.get(slot);
    }

    // Ships

    public Refusal whyNotSell(RunShip s) {
        if (state.pendingMerge != 0) return Refusal.MERGE_PENDING;
        return s.active && active().size() == 1 ? Refusal.LAST_ACTIVE_SHIP : null;
    }

    public void sell(RunShip s) {
        requireAllowed(whyNotSell(s));
        state.fragments += sellValue(s);
        state.ships.remove(s);
        fixFlagship();
    }

    public Refusal whyNotBench(RunShip s) {
        if (state.pendingMerge != 0) return Refusal.MERGE_PENDING;
        if (!s.active) return Refusal.ALREADY_THERE;
        if (active().size() == 1) return Refusal.LAST_ACTIVE_SHIP;
        return bench().size() >= rules.benchSize ? Refusal.NO_ROOM : null;
    }

    public void toBench(RunShip s) {
        requireAllowed(whyNotBench(s));
        s.active = false;
        fixFlagship();
    }

    public Refusal whyNotActivate(RunShip s) {
        if (state.pendingMerge != 0) return Refusal.MERGE_PENDING;
        if (s.active) return Refusal.ALREADY_THERE;
        return fits(dp(s)) ? null : Refusal.OVER_DP_LIMIT;
    }

    public void toFleet(RunShip s) {
        requireAllowed(whyNotActivate(s));
        s.active = true;
    }

    public Refusal whyNotFlagship(RunShip s) {
        if (state.pendingMerge != 0) return Refusal.MERGE_PENDING;
        return s.active ? null : Refusal.NOT_ACTIVE;
    }

    public void setFlagship(RunShip s) {
        requireAllowed(whyNotFlagship(s));
        state.flagship = s.uid;
    }

    /**
     * Forgets hulls that left the Ship Pool, for example because their mod was removed. Returns false when
     * no ship is left to play with.
     */
    public boolean dropMissingHulls() {
        state.ships.removeIf(s -> pool.get(s.hullId) == null);
        for (int i = 0; i < state.offers.size(); i++) {
            Offer o = state.offers.get(i);
            if (o != null && pool.get(o.hullId) == null) state.offers.set(i, null);
        }
        if (pendingMerge() == null) state.pendingMerge = 0;
        if (active().isEmpty()) {
            for (RunShip s : bench()) if (fits(dp(s))) s.active = true;
        }
        if (active().isEmpty()) return false;
        fixFlagship();
        return true;
    }

    /** If the flagship left the fleet, the active ship with the most DP takes over. */
    private void fixFlagship() {
        RunShip best = null;
        for (RunShip s : active()) {
            if (s.uid == state.flagship) return;
            if (best == null || dp(s) > dp(best)) best = s;
        }
        state.flagship = best.uid;
    }

    // Merge

    /** The merged ship waiting for its officer, or null. */
    public RunShip pendingMerge() {
        for (RunShip s : state.ships) if (s.uid == state.pendingMerge) return s;
        return null;
    }

    /** Ends a Merge with the personality the player picked. */
    public void chooseOfficer(String personality, List<String> skillIds) {
        RunShip s = pendingMerge();
        if (s == null) throw new IllegalStateException("No Merge is waiting");
        s.officer = Officer.roll(s.stars, personality, skillIds, random);
        state.pendingMerge = 0;
    }

    /** Merges three copies, then the results. The merged ship keeps an active copy's place, and the flag. */
    private void merge(String hullId, int stars) {
        if (stars == MAX_STARS || copies(hullId, stars) < COPIES_TO_MERGE) return;
        RunShip kept = null;
        List<RunShip> copies = new ArrayList<>();
        for (RunShip s : state.ships) {
            if (s.stars != stars || !s.hullId.equals(hullId)) continue;
            copies.add(s);
            if (kept == null || (s.active && !kept.active) || s.uid == state.flagship) kept = s;
        }
        for (RunShip s : copies) if (s != kept) state.ships.remove(s);
        kept.stars++;
        kept.officer = null;
        state.pendingMerge = kept.uid;
        merge(hullId, stars + 1);
        fixFlagship();
    }

    private RunShip add(String hullId, boolean active) {
        RunShip s = new RunShip();
        s.uid = state.nextUid++;
        s.hullId = hullId;
        s.active = active;
        state.ships.add(s);
        return s;
    }

    private Refusal pending() {
        return state.pendingMerge != 0 ? Refusal.MERGE_PENDING : null;
    }

    private static void requireAllowed(Refusal why) {
        if (why != null) throw new IllegalStateException("Refused: " + why);
    }
}
