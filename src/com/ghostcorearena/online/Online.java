package com.ghostcorearena.online;

import java.awt.Color;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.function.BiConsumer;
import java.util.function.Consumer;

import org.json.JSONException;
import org.json.JSONObject;

import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.combat.PlayerSwap;
import com.ghostcorearena.net.ApiError;
import com.ghostcorearena.net.ArenaApi;
import com.ghostcorearena.net.Mailbox;
import com.ghostcorearena.net.Messages.Earnings;
import com.ghostcorearena.net.Messages.FightStatus;
import com.ghostcorearena.net.Messages.Ladder;
import com.ghostcorearena.net.Messages.RunStatus;
import com.ghostcorearena.net.Report;
import com.ghostcorearena.net.Ruleset;
import com.ghostcorearena.net.Uplink;
import com.ghostcorearena.rules.ShipPool;
import com.ghostcorearena.rules.Shop;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.run.GameHulls;
import com.ghostcorearena.run.RunManager;
import com.ghostcorearena.util.GCAConstants;
import com.ghostcorearena.util.GCALog;

/**
 * Online play for the current save. Nothing here waits: answers come back through callbacks, on the game's thread.
 * It tells the player when the connection is back, and what became of the reports.
 */
public final class Online implements EveryFrameScript, Uplink.Listener {
    private static final String SERVER = "https://arena.paulroussel.fr";
    private static final String LOCAL_SERVER = "http://127.0.0.1:";
    private static final float FIRST_RETRY = 60f;
    private static final float LAST_RETRY = 900f;

    /** Replaced on each load, so an answer meant for another save is never read. */
    private static Online current;

    private final Account account;
    private final CommonFile rulesetFile;
    private final ArenaApi api;
    private final Mailbox mailbox = new Mailbox(e -> GCALog.error("An answer of the server was not handled", e));
    private final Uplink uplink;
    private final String fingerprint = ModSet.fingerprint();

    /** Where messages go while the Arena's dialog is open; else to the campaign's message list. */
    private BiConsumer<String, Color> dialog;
    private boolean connectionLost;
    private float retryDelay = FIRST_RETRY;
    private float untilRetry = 5f;

    private Online() {
        // A server on this computer, for tests: GCA_SERVER=http://127.0.0.1:8080 ./run.sh
        String local = System.getenv("GCA_SERVER");
        boolean test = local != null && local.startsWith(LOCAL_SERVER);
        String prefix = test ? "gca_local_" : "";
        account = new Account(new CommonFile(prefix + GCAConstants.FILE_ACCOUNT));
        rulesetFile = new CommonFile(prefix + GCAConstants.FILE_RULESET);
        api = new ArenaApi(test ? local : SERVER, ModSet.ownVersion());
        api.setToken(account.token());
        uplink = new Uplink(api, mailbox, Online::outbox, this);
        if (test) GCALog.info("Online play uses the test server " + local);
    }

    /** Call on every load. */
    public static void start() {
        current = new Online();
        if (GameHulls.ruleset() == null) current.loadRuleset();
        Global.getSector().addTransientScript(current);
    }

    public static Online get() {
        return current;
    }

    // Account

    /** False until the player has said whether they want to play online. */
    public boolean isDecided() {
        return account.isDecided();
    }

    /** The player agreed to play online and has a name there. */
    public boolean isOn() {
        return account.isOnline();
    }

    /** This Run goes through the server. */
    public boolean covers(ArenaRun run) {
        return isOn() && run.serverId != null;
    }

    public String playerName() {
        return account.name();
    }

    public void chooseOffline() {
        account.chooseOffline();
        GCALog.info("The player chose to play offline");
    }

    public void join(String name, Runnable ok, Consumer<ApiError> failed) {
        ask(api.createPlayer(name), p -> {
            account.create(p.token(), p.player().name());
            api.setToken(p.token());
            memory().set(GCAConstants.MEM_EARNED, 0L);
            GCALog.info("Online play is on");
            ok.run();
        }, failed);
    }

    public void rename(String name, Runnable ok, Consumer<ApiError> failed) {
        ask(api.rename(name), p -> {
            account.setName(p.name());
            ok.run();
        }, failed);
    }

    /** Deletes the player and all their fleets on the server. */
    public void deletePlayer(Runnable ok, Consumer<ApiError> failed) {
        ask(api.deletePlayer(), nothing -> {
            leave();
            account.chooseOffline();
            GCALog.info("The player deleted their online data");
            ok.run();
        }, failed);
    }

    private void leave() {
        api.setToken(null);
        outbox().clear();
        ArenaRun run = RunManager.get();
        if (run != null) RunManager.leaveServer(run);
    }

    // Runs

    /**
     * Prepares a Run that the server knows.
     *
     * @param ok gets a Run that {@link RunManager#begin} can start
     */
    public void prepareRun(FactionAPI faction, Consumer<ArenaRun> ok, Consumer<ApiError> failed) {
        if (GameHulls.ruleset() == null) {
            fetchRuleset(() -> prepareRun(faction, false, ok, failed), failed);
        } else {
            prepareRun(faction, true, ok, failed);
        }
    }

    private void prepareRun(FactionAPI faction, boolean mayFetch, Consumer<ArenaRun> ok, Consumer<ApiError> failed) {
        ArenaRun run = RunManager.draw(faction);
        if (run == null) {
            failed.accept(new ApiError("no_ship", false, "This faction has no ship to lend any more"));
            return;
        }
        List<String> pool = new ShipPool(run.hulls).hullIds();
        ask(api.startRun(fingerprint, GameHulls.ruleset().version, run.factionId, run.startingHullId, pool), s -> {
            run.serverId = s.id();
            run.rated = s.rated();
            if (!s.rated()) GCALog.warn("The server does not rate this Run");
            ok.accept(run);
        }, e -> {
            if (mayFetch && e.needsRuleset()) {
                fetchRuleset(() -> prepareRun(faction, false, ok, failed), failed);
            } else {
                failed.accept(e);
            }
        });
    }

    private void fetchRuleset(Runnable ok, Consumer<ApiError> failed) {
        ask(api.submitHulls(fingerprint, ModSet.hulls()), r -> {
            GameHulls.use(r);
            try {
                rulesetFile.write(new JSONObject().put("fingerprint", fingerprint).put("ruleset", r.toJson()));
            } catch (JSONException e) {
                throw new IllegalStateException(e);
            }
            ok.run();
        }, failed);
    }

    /** The last numbers received also serve offline Runs, if the mods are still the same. */
    private void loadRuleset() {
        JSONObject j = rulesetFile.read();
        if (j == null || !fingerprint.equals(j.optString("fingerprint"))) return;
        try {
            GameHulls.use(Ruleset.of(j.getJSONObject("ruleset")));
        } catch (JSONException | IllegalArgumentException e) {
            GCALog.warn("Could not read the saved numbers: " + e.getMessage());
        }
    }

    /**
     * Sends the fleet and gets the opponent. After a failure, {@link #covers} tells whether the Run can still go on
     * online.
     */
    public void sendFleet(ArenaRun run, Consumer<FightStatus> ok, Consumer<ApiError> failed) {
        // The server must know how the earlier fights went before it opens a Cycle.
        flush(error -> {
            if (error != null) failed.accept(error);
            else if (!covers(run)) failed.accept(new ApiError("run_closed", false, "This Run is over for the server"));
            else sendFleet(run, true, ok, failed);
        });
    }

    private void sendFleet(ArenaRun run, boolean mayFetch, Consumer<FightStatus> ok, Consumer<ApiError> failed) {
        Shop shop = RunManager.shop(run);
        ask(api.sendFleet(run.serverId, run.shop.cycle, shop.tier(), shop.active(), run.shop.flagship), s -> {
            run.rated = s.run().rated();
            if (!s.problems().isEmpty()) GCALog.warn("The server refused this fleet: " + s.problems());
            ok.accept(s);
        }, e -> {
            if (mayFetch && e.needsRuleset()) fetchRuleset(() -> sendFleet(run, false, ok, failed), failed);
            else lose(run, e, failed);
        });
    }

    /** Tells the server that the fight begins. Its answer may be that the fight is already decided. */
    public void startFight(ArenaRun run, Consumer<FightStatus> ok, Consumer<ApiError> failed) {
        ask(api.startFight(run.serverId, run.shop.cycle, UUID.randomUUID().toString()), ok, e -> lose(run, e, failed));
    }

    private void lose(ArenaRun run, ApiError e, Consumer<ApiError> failed) {
        if (!e.blocksAll()) {
            GCALog.warn("The Run cannot go on online: " + e.code + ", " + e.getMessage());
            RunManager.leaveServer(run);
        }
        failed.accept(e);
    }

    /** Saves the report and sends it now if possible, else as soon as the server answers again. */
    public void send(Report report) {
        outbox().add(report);
        flush(error -> {
            if (error == null || error.is(ApiError.UNKNOWN_PLAYER)) return;
            say(explain(error) + " Your result is kept, and will be sent by itself when the server answers.",
                    Misc.getNegativeHighlightColor());
        });
    }

    public void reportName(ArenaRun run, Runnable ok, Consumer<ApiError> failed) {
        ask(api.reportName(run.serverId, run.shop.cycle), nothing -> ok.run(), failed);
    }

    // Ladder and Ghost Earnings

    public void ladder(Consumer<Ladder> ok, Consumer<ApiError> failed) {
        ask(api.ladder(), ok, failed);
    }

    /** Asks the server once per day; other visits get the same answer. */
    public void earnings(Consumer<Earnings> ok) {
        long today = LocalDate.now(ZoneOffset.UTC).toEpochDay();
        Earnings known = account.earnings(today);
        if (known != null) {
            ok.accept(known);
            return;
        }
        ask(api.earnings(), e -> {
            account.setEarnings(e, today);
            ok.accept(e);
        }, error -> {
            if (isOn()) say(explain(error), Misc.getNegativeHighlightColor());
        });
    }

    // Reports

    @SuppressWarnings("unchecked")
    private static List<Report> outbox() {
        List<Report> l = (List<Report>) memory().get(GCAConstants.MEM_OUTBOX);
        if (l == null) {
            l = new ArrayList<>();
            memory().set(GCAConstants.MEM_OUTBOX, l);
        }
        return l;
    }

    private void flush(Consumer<ApiError> done) {
        if (!isOn()) {
            done.accept(null);
            return;
        }
        uplink.flush(error -> {
            if (error != null) noteFailure(error);
            untilRetry = retryDelay;
            retryDelay = error == null ? FIRST_RETRY : Math.min(LAST_RETRY, 2f * retryDelay);
            done.accept(error);
        });
    }

    @Override
    public void sent(Report report, RunStatus status, boolean ratedNow) {
        noteSuccess();
        ArenaRun run = RunManager.get();
        if (run != null && report.runId.equals(run.serverId)) run.rated = status.rated();
        if (!ratedNow) return;
        if (status.ratingChange() == null) {
            say(status.rated() ? "Your Rating does not change: this Run only met Bot Fleets."
                    : "Your Rating does not change: this Run does not count.", Misc.getGrayColor());
            return;
        }
        int change = status.ratingChange();
        say("Your Rating is now " + status.rating() + " (" + (change < 0 ? "" : "+") + change + ").",
                change < 0 ? Misc.getNegativeHighlightColor() : Misc.getPositiveHighlightColor());
    }

    @Override
    public void dropped(Report report, ApiError why) {
        GCALog.warn("The server refused a report: " + why.code + ", " + why.getMessage());
        ArenaRun run = RunManager.get();
        if (run == null || !report.runId.equals(run.serverId)) return;
        RunManager.leaveServer(run);
        say("The Arena server has closed this Run. You can finish it against Bot Fleets, but it no longer counts "
                + "for your Rating.", Misc.getNegativeHighlightColor());
    }

    // Connection

    private <T> void ask(CompletableFuture<T> call, Consumer<? super T> ok, Consumer<ApiError> failed) {
        mailbox.expect(call, answer -> {
            noteSuccess();
            ok.accept(answer);
        }, error -> {
            noteFailure(error);
            failed.accept(error);
        });
    }

    private void noteSuccess() {
        if (!connectionLost) return;
        connectionLost = false;
        GCALog.info("The server answers again");
        say("The connection to the Arena server is back.", Misc.getPositiveHighlightColor());
    }

    /** Whoever asked tells the player, except when the account is gone. */
    private void noteFailure(ApiError e) {
        if (e.is(ApiError.UNKNOWN_PLAYER) && isOn()) {
            GCALog.warn("The server does not know this player any more");
            leave();
            account.forget();
            say("The Arena server no longer knows you. It deletes players who stay away for 6 months.",
                    Misc.getNegativeHighlightColor());
            return;
        }
        if (!e.temporary || connectionLost) return;
        connectionLost = true;
        GCALog.warn("The server does not answer: " + e.code + ", " + e.getMessage());
    }

    /** One sentence for the player. */
    public static String explain(ApiError e) {
        if (e.is(ApiError.OFFLINE) || e.is(ApiError.BAD_ANSWER)) return "The Arena server cannot be reached.";
        if (e.is("too_many_requests")) return "The Arena server asks you to wait a minute.";
        if (e.temporary) return "The Arena server has a problem.";
        return e.getMessage() + ".";
    }

    /** While it is set, messages go there. */
    public void setDialog(BiConsumer<String, Color> dialog) {
        this.dialog = dialog;
    }

    private void say(String text, Color color) {
        if (dialog != null) dialog.accept(text, color);
        else Global.getSector().getCampaignUI().addMessage("Ghost Core Arena: " + text, color);
    }

    /** Reads the answers that came. Also called by the dialog, which needs them at once. */
    public void readAnswers() {
        // Nothing may be paid or changed while the Run fleet is in the place of the real one.
        if (!PlayerSwap.isActive()) mailbox.open();
    }

    private static MemoryAPI memory() {
        return Global.getSector().getMemoryWithoutUpdate();
    }

    // Script

    @Override
    public void advance(float amount) {
        readAnswers();
        if (!isOn()) return;
        untilRetry -= amount;
        if (untilRetry > 0f) return;
        untilRetry = retryDelay;
        if (!outbox().isEmpty()) flush(error -> {});
    }

    @Override
    public boolean isDone() {
        return false;
    }

    @Override
    public boolean runWhilePaused() {
        return true;
    }
}
