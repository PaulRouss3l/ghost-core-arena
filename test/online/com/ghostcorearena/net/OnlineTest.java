package com.ghostcorearena.net;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import org.json.JSONObject;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import com.ghostcorearena.net.Messages.FightStatus;
import com.ghostcorearena.net.Messages.RunStatus;
import com.ghostcorearena.rules.BotPlayer;
import com.ghostcorearena.rules.PoolShip;
import com.ghostcorearena.rules.RunShip;
import com.ghostcorearena.rules.ShipPool;
import com.ghostcorearena.rules.Shop;
import com.ghostcorearena.rules.Vanilla;
import com.sun.net.httpserver.HttpServer;

/** The mod's network code against the real server, which {@code ./test.sh --online} starts. */
class OnlineTest {
    private static final String SERVER = System.getProperty("gca.server");
    private static final String VERSION = "0.1.0";
    private static final String PRINT = "0123456789abcdef".repeat(4);

    /** The server lets one address create 5 players per hour, so the tests share two. */
    private static ArenaApi mia;
    private static ArenaApi owner;
    private static Ruleset ruleset;

    @BeforeAll
    static void players() {
        mia = player("Mia");
        owner = player("Owner");
        ruleset = mia.submitHulls(PRINT, Vanilla.HULLS).join();
    }

    private static ArenaApi player(String name) {
        ArenaApi api = new ArenaApi(SERVER, VERSION);
        api.setToken(api.createPlayer(name).join().token());
        return api;
    }

    /** A Run played by a bot, as the game sends it. */
    private static final class Game {
        final ArenaApi api;
        final BotPlayer bot;
        final RunStatus run;

        Game(ArenaApi api, long seed) {
            this.api = api;
            Random random = new Random(seed);
            ShipPool all = new ShipPool(ruleset.ships);
            PoolShip first = all.pickStartingShip(all.hullIds(), random);
            ShipPool pool = all.drawForRun(first, List.of(), ruleset.shop, random);
            bot = new BotPlayer(first, ruleset.shop, pool, Vanilla.SKILLS, random);
            run = api.startRun(PRINT, ruleset.version, "hegemony", first.hullId, pool.hullIds()).join();
        }

        FightStatus send(int cycle) {
            Shop shop = bot.playTo(cycle);
            return api.sendFleet(run.id(), cycle, shop.tier(), shop.active(), shop.state().flagship).join();
        }
    }

    private static ApiError error(CompletableFuture<?> call) {
        return ApiError.of(assertThrows(CompletionException.class, call::join));
    }

    /** What the game does each frame, until this call is answered. */
    private static ApiError flush(Uplink uplink, Mailbox mailbox) throws InterruptedException {
        ApiError[] error = new ApiError[1];
        boolean[] done = new boolean[1];
        uplink.flush(e -> {
            error[0] = e;
            done[0] = true;
        });
        for (int i = 0; i < 2000 && !done[0]; i++) {
            mailbox.open();
            Thread.sleep(5);
        }
        assertTrue(done[0], "no answer");
        return error[0];
    }

    private static FightStats stats() {
        FightStats s = new FightStats();
        s.seconds = 90;
        for (List<FightStats.Ship> side : List.of(s.player, s.opponent)) {
            FightStats.Ship ship = new FightStats.Ship();
            ship.hullId = "lasher";
            ship.stars = 1;
            ship.hitpoints = 3000;
            ship.dealt.add(10.6, 20, 30, 40);
            // Some mods do this.
            ship.hardestHit = Double.POSITIVE_INFINITY;
            ship.taken.add(1, 2, Double.NaN, 4);
            side.add(ship);
        }
        return s;
    }

    private static Mailbox mailbox() {
        return new Mailbox(e -> {
            throw e;
        });
    }

    /** Remembers what happened to the reports. */
    private static final class Log implements Uplink.Listener {
        final List<RunStatus> rated = new ArrayList<>();
        final List<String> dropped = new ArrayList<>();
        int sent;

        @Override
        public void sent(Report report, RunStatus run, boolean ratedNow) {
            sent++;
            if (ratedNow) rated.add(run);
        }

        @Override
        public void dropped(Report report, ApiError why) {
            dropped.add(why.code);
        }
    }

    @Test
    void theServersNumbersAreTheBuiltInOnes() throws Exception {
        assertEquals(Vanilla.POOL.hullIds(), new ShipPool(ruleset.ships).hullIds());
        for (PoolShip s : ruleset.ships) {
            PoolShip own = Vanilla.POOL.get(s.hullId);
            assertEquals(own.rarity, s.rarity);
            assertEquals(own.variantId, s.variantId);
            assertEquals(own.dp, s.dp);
        }
        Ruleset copy = Ruleset.of(new JSONObject(ruleset.toJson().toString()));
        assertEquals(ruleset.version, copy.version);
        assertEquals(ruleset.ships.size(), copy.ships.size());
        for (int t = 1; t <= copy.shop.tiers(); t++) assertEquals(ruleset.shop.dpLimit(t), copy.shop.dpLimit(t));
    }

    @Test
    void aGhostFleetArrivesAsItLeft() throws Exception {
        Game theirs = new Game(owner, 1);
        // Late enough to have merged ships with officers.
        for (int c = 1; c <= 9; c++) {
            FightStatus s = theirs.send(c);
            assertEquals(List.of(), s.problems());
            assertTrue(s.run().rated());
            if (c < 9) owner.sendResult(theirs.run.id(), c, true, false, null).join();
        }
        Game mine = new Game(mia, 2);
        boolean met = false;
        boolean officers = false;
        // The same player comes once per Run, so start Runs until the last Cycle's fleet is the one met.
        for (int c = 1; c <= 9; c++) {
            if (c < 9) {
                mia.sendResult(mine.run.id(), c, true, true, null).join();
                continue;
            }
            FightStatus s = mine.send(c);
            assertNotNull(s.ghost());
            assertEquals("Owner", s.ghost().name());
            assertEquals("hegemony", s.ghost().factionId());
            List<RunShip> sent = theirs.bot.shop().active();
            assertEquals(sent.size(), s.ghost().ships().size());
            for (int i = 0; i < sent.size(); i++) {
                RunShip a = sent.get(i);
                RunShip b = s.ghost().ships().get(i);
                assertEquals(a.hullId, b.hullId);
                assertEquals(a.stars, b.stars);
                assertEquals(a.officer == null, b.officer == null);
                if (a.officer != null) {
                    officers = true;
                    assertEquals(a.officer.personality, b.officer.personality);
                    assertEquals(a.officer.level, b.officer.level);
                    assertEquals(a.officer.skills, b.officer.skills);
                }
                assertEquals(a.uid == theirs.bot.shop().state().flagship, b.uid == s.ghost().flagship());
            }
            met = true;
            mia.reportName(mine.run.id(), c).join();
        }
        assertTrue(met && officers, "the fleet had no officer: pick another seed");

        // Two starts are allowed. The third one loses the fight, which pays the ghost's owner.
        assertNull(mia.startFight(mine.run.id(), 9, UUID.randomUUID().toString()).join().won());
        assertEquals(2, mia.startFight(mine.run.id(), 9, UUID.randomUUID().toString()).join().attempts());
        assertEquals(false, mia.startFight(mine.run.id(), 9, UUID.randomUUID().toString()).join().won());
        Messages.Earnings earned = owner.earnings().join();
        assertEquals(500, earned.total());
        assertEquals("Mia", earned.recent().get(0).beaten());
        assertEquals(earned, Messages.Earnings.of(new JSONObject(earned.toJson().toString())));

        Mailbox mailbox = mailbox();
        List<Report> outbox = new ArrayList<>(List.of(Report.end(mine.run.id())));
        Log log = new Log();
        assertNull(flush(new Uplink(mia, mailbox, () -> outbox, log), mailbox));
        assertEquals(1, log.rated.size());
        assertTrue(log.rated.get(0).ratingChange() < 0);
        Messages.Ladder ladder = mia.ladder().join();
        assertEquals("Mia", ladder.top().get(ladder.me().rank() - 1).name());
        assertEquals(log.rated.get(0).rating(), ladder.me().rating());
    }

    @Test
    void reportsWaitForTheServerAndKeepTheirOrder() throws Exception {
        Game game = new Game(mia, 3);
        String run = game.run.id();
        List<Report> outbox = new ArrayList<>();
        // Ten fights won against bots without a connection, then Endless.
        for (int c = 1; c <= 11; c++) outbox.add(Report.fight(run, c, true, true, stats()));
        Mailbox mailbox = mailbox();
        Log log = new Log();

        ArenaApi nobody = new ArenaApi("http://127.0.0.1:1", VERSION);
        ApiError down = flush(new Uplink(nobody, mailbox, () -> outbox, log), mailbox);
        assertEquals(ApiError.OFFLINE, down.code);
        assertTrue(down.temporary);
        assertEquals(11, outbox.size());

        // Sent again although the first answer was lost.
        mia.sendResult(run, 1, true, true, null).join();
        assertNull(flush(new Uplink(mia, mailbox, () -> outbox, log), mailbox));
        assertEquals(11, log.sent);
        assertTrue(outbox.isEmpty());
        assertEquals(List.of(), log.dropped);
        assertEquals(1, log.rated.size());
        assertNull(log.rated.get(0).ratingChange());
    }

    @Test
    void aReportTheServerRefusesDoesNotBlockTheOthers() throws Exception {
        Game game = new Game(mia, 4);
        List<Report> outbox = new ArrayList<>(List.of(Report.fight("nothing", 1, true, true, null),
                Report.fight(game.run.id(), 3, true, true, null), Report.fight(game.run.id(), 1, true, true, null)));
        Mailbox mailbox = mailbox();
        Log log = new Log();
        assertNull(flush(new Uplink(mia, mailbox, () -> outbox, log), mailbox));
        assertEquals(List.of("unknown_run", "wrong_cycle"), log.dropped);
        assertEquals(1, log.sent);
    }

    @Test
    void errorsSayWhatToDo() {
        ApiError name = error(mia.rename("x"));
        assertTrue(name.is(ApiError.BAD_NAME) && !name.blocksAll());
        assertEquals("Mia", mia.rename("Mia").join().name());

        ApiError old = error(new ArenaApi(SERVER, "0.0.1").createPlayer("Zoe"));
        assertTrue(old.is(ApiError.UPDATE_REQUIRED) && old.blocksAll() && !old.temporary);

        ArenaApi stranger = new ArenaApi(SERVER, VERSION);
        stranger.setToken("nobody");
        ApiError unknown = error(stranger.ladder());
        assertTrue(unknown.is(ApiError.UNKNOWN_PLAYER) && !unknown.temporary);

        assertTrue(error(mia.startRun(PRINT, "old", "hegemony", "wolf", List.of())).needsRuleset());
        assertTrue(error(mia.startRun("f".repeat(64), ruleset.version, "hegemony", "wolf", List.of())).needsRuleset());
    }

    @Test
    void anotherSitesPageIsNotAnAnswer() throws Exception {
        HttpServer page = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        page.createContext("/", x -> {
            byte[] html = "<html>Please log in</html>".getBytes();
            x.sendResponseHeaders(200, html.length);
            x.getResponseBody().write(html);
            x.close();
        });
        page.start();
        try {
            ApiError e = error(new ArenaApi("http://127.0.0.1:" + page.getAddress().getPort(), VERSION).ladder());
            assertTrue(e.is(ApiError.BAD_ANSWER) && e.temporary);
        } finally {
            page.stop(0);
        }
    }

    @Test
    void aDeletedPlayerIsGone() {
        ArenaApi leaver = player("Leaver");
        leaver.deletePlayer().join();
        ApiError e = error(leaver.earnings());
        assertTrue(e.is(ApiError.UNKNOWN_PLAYER));
        assertFalse(e.temporary);
    }
}
