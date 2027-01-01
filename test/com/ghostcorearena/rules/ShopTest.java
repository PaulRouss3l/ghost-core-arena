package com.ghostcorearena.rules;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ShopTest {
    private final ShopRules rules = ShopRules.builtIn();
    private Shop shop;
    private ShopState state;

    @BeforeEach
    void newRun() {
        shop = Shop.start(Vanilla.POOL.get("omen"), rules, Vanilla.POOL, new Random(7));
        state = shop.state();
    }

    private void offer(String hullId) {
        Offer o = new Offer();
        o.hullId = hullId;
        state.offers.set(0, o);
    }

    private void buy(String hullId) {
        state.fragments = 100;
        offer(hullId);
        shop.buy(0);
    }

    private RunShip owned(String hullId, int stars) {
        return state.ships.stream().filter(s -> s.hullId.equals(hullId) && s.stars == stars).findFirst().orElseThrow();
    }

    @Test
    void firstVisit() {
        assertEquals(1, state.cycle);
        assertEquals(10, state.fragments);
        assertEquals(1, shop.tier());
        assertEquals(4, state.offers.size());
        assertEquals("omen", owned("omen", 1).hullId);
        assertEquals(owned("omen", 1).uid, state.flagship);
    }

    @Test
    void onlyFiveFragmentsCarryOver() {
        state.fragments = 9;
        shop.nextCycle();
        assertEquals(15, state.fragments);
        state.fragments = 3;
        shop.nextCycle();
        assertEquals(13, state.fragments);
    }

    @Test
    void aHigherTierEarnsMore() {
        state.xp = rules.xpFor(5) - rules.xpPerCycle;
        state.fragments = 0;
        assertEquals(4, shop.tier());
        // The free XP of the new Cycle counts first.
        shop.nextCycle();
        assertEquals(13, state.fragments);
        state.xp = rules.xpFor(6);
        state.fragments = 0;
        shop.nextCycle();
        assertEquals(14, state.fragments);
    }

    @Test
    void freeXpReachesTheTiersAtTheDesignedCycles() {
        int[] tierAtCycle = {1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 4};
        for (int i = 0; i < tierAtCycle.length; i++) {
            assertEquals(tierAtCycle[i], shop.tier(), "Cycle " + (i + 1));
            shop.nextCycle();
        }
    }

    @Test
    void newTierRaisesTheDpLimitNowAndTheOffersAtTheNextRoll() {
        state.fragments = 100;
        for (int i = 0; i < 3; i++) shop.buyXp();
        assertEquals(3, shop.tier());
        assertEquals(40, shop.dpLimit());
        assertEquals(4, state.offers.size());
        shop.reroll();
        assertEquals(5, state.offers.size());
    }

    @Test
    void frozenOffersSurviveRerollsAndCycles() {
        offer("paragon");
        shop.setFrozen(0, true);
        shop.reroll();
        shop.nextCycle();
        assertEquals("paragon", state.offers.get(0).hullId);
        for (int i = 1; i < 4; i++) assertFalse(state.offers.get(i).frozen);
    }

    @Test
    void shipOverTheDpLimitGoesToTheBench() {
        buy("hammerhead");
        assertFalse(owned("hammerhead", 1).active);
        assertEquals(Refusal.OVER_DP_LIMIT, shop.whyNotActivate(owned("hammerhead", 1)));
        assertEquals(6, shop.activeDp());
    }

    @Test
    void refusesWithoutFragmentsRoomOrOffer() {
        offer("medusa");
        state.fragments = 6;
        assertEquals(Refusal.NO_FRAGMENTS, shop.whyNotBuy(0));
        assertThrows(IllegalStateException.class, () -> shop.buy(0));
        for (String s : List.of("hammerhead", "sunder", "condor", "hammerhead", "sunder")) buy(s);
        assertEquals(5, shop.bench().size());
        assertEquals(Refusal.NO_OFFER, shop.whyNotBuy(0));
        offer("medusa");
        assertEquals(Refusal.NO_ROOM, shop.whyNotBuy(0));
        offer("hammerhead");
        assertNull(shop.whyNotBuy(0), "a full Bench still takes the copy that completes a Merge");
        shop.buy(0);
        assertEquals(4, shop.bench().size());
        assertFalse(owned("hammerhead", 2).active);
    }

    @Test
    void mergeTakesTheActivePlaceCountsDpOnceAndWaitsForAnOfficer() {
        buy("wolf");
        buy("hammerhead");
        buy("wolf");
        assertTrue(owned("wolf", 1).active);
        assertTrue(shop.completesMerge("wolf"));
        buy("wolf");
        RunShip merged = owned("wolf", 2);
        assertSame(merged, shop.pendingMerge());
        assertTrue(merged.active);
        assertEquals(11, shop.activeDp());
        assertEquals(Refusal.MERGE_PENDING, shop.whyNotReroll());
        assertEquals(Refusal.MERGE_PENDING, shop.whyNotSell(merged));
        assertThrows(IllegalStateException.class, shop::nextCycle);
        shop.chooseOfficer("steady", Vanilla.SKILLS);
        assertEquals("steady", merged.officer.personality);
        assertEquals(2, merged.officer.level);
        assertEquals(2, merged.officer.skills.size());
        assertNull(shop.pendingMerge());
    }

    @Test
    void nineCopiesMakeThreeStarsWithANewOfficer() {
        for (int i = 0; i < 9; i++) {
            buy("wolf");
            if (shop.pendingMerge() != null) shop.chooseOfficer("reckless", Vanilla.SKILLS);
        }
        assertEquals(2, state.ships.size());
        RunShip s = owned("wolf", 3);
        assertEquals(5, s.officer.level);
        assertEquals(5, s.officer.skills.stream().distinct().count());
        for (int i = 0; i < 3; i++) buy("wolf");
        assertEquals(1, shop.copies("wolf", 3));
        assertEquals(1, shop.copies("wolf", 2));
    }

    @Test
    void mergedFlagshipStaysTheFlagship() {
        buy("omen");
        shop.setFlagship(state.ships.get(1));
        buy("omen");
        assertEquals(owned("omen", 2).uid, state.flagship);
    }

    @Test
    void biggestActiveShipReplacesASoldFlagship() {
        state.xp = rules.xpFor(6);
        buy("wolf");
        buy("aurora");
        shop.sell(owned("omen", 1));
        assertEquals(owned("aurora", 1).uid, state.flagship);
        shop.toBench(owned("aurora", 1));
        assertEquals(owned("wolf", 1).uid, state.flagship);
        assertEquals(Refusal.LAST_ACTIVE_SHIP, shop.whyNotSell(owned("wolf", 1)));
        assertEquals(Refusal.LAST_ACTIVE_SHIP, shop.whyNotBench(owned("wolf", 1)));
        assertEquals(Refusal.NOT_ACTIVE, shop.whyNotFlagship(owned("aurora", 1)));
    }

    @Test
    void hullsOfARemovedModAreForgotten() {
        buy("wolf");
        state.ships.get(0).hullId = "gone";
        offer("gone");
        assertTrue(shop.dropMissingHulls());
        assertNull(state.offers.get(0));
        assertEquals(1, state.ships.size());
        assertEquals(owned("wolf", 1).uid, state.flagship);
        owned("wolf", 1).hullId = "gone";
        assertFalse(shop.dropMissingHulls());
    }

    @Test
    void sellValues() {
        buy("wolf");
        RunShip wolf = owned("wolf", 1);
        assertEquals(1, shop.sellValue(wolf));
        wolf.stars = 2;
        assertEquals(3, shop.sellValue(wolf));
        wolf.stars = 3;
        assertEquals(9, shop.sellValue(wolf));
        int before = state.fragments;
        shop.sell(wolf);
        assertEquals(before + 9, state.fragments);
    }

    @Test
    void lastTierCannotBeRaised() {
        state.xp = rules.xpFor(6);
        state.fragments = 100;
        assertEquals(Refusal.MAX_TIER, shop.whyNotBuyXp());
    }

    @Test
    void rolledRaritiesFollowTheOdds() {
        state.xp = rules.xpFor(6);
        int[] seen = new int[5];
        int rolls = 20000;
        for (int i = 0; i < rolls; i++) {
            state.fragments = 1;
            shop.reroll();
            for (Offer o : state.offers) seen[shop.info(o.hullId).rarity.ordinal()]++;
        }
        for (Rarity r : Rarity.values()) {
            assertEquals(rules.odds(6, r), 100.0 * seen[r.ordinal()] / (rolls * 6), 0.7, r.name());
        }
    }

    @Test
    void rulesRejectBadNumbers() {
        int[] five = {2, 3, 5, 7, 10};
        int[] sell = {1, 1, 2, 3, 5};
        assertThrows(IllegalArgumentException.class, () -> new ShopRules(10, 5, 1, 5, 2, 4, 4, 6, 2, five, sell,
                new int[] {0}, new int[] {15}, new int[] {0}, new int[] {4}, new int[][] {{70, 20, 0, 0, 0}}));
        assertThrows(IllegalArgumentException.class, () -> new ShopRules(10, 5, 1, 5, 2, 4, 4, 6, 2, five, five,
                new int[] {0}, new int[] {15}, new int[] {0}, new int[] {4}, new int[][] {{70, 30, 0, 0, 0}}));
    }
}
