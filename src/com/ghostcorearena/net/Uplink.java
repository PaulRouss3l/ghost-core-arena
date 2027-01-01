package com.ghostcorearena.net;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.function.Consumer;
import java.util.function.Supplier;

import com.ghostcorearena.net.Messages.RunStatus;
import com.ghostcorearena.rules.RunGoal;

/**
 * Sends the saved {@link Report}s, one at a time and in order: the server refuses a Cycle when an earlier one is
 * missing. Sending one twice is harmless, so a report only leaves the list once it was answered.
 */
public final class Uplink {

    public interface Listener {
        /** @param ratedNow this report is the one that made the Run count for the Rating */
        void sent(Report report, RunStatus run, boolean ratedNow);

        /** The server will never take it. */
        void dropped(Report report, ApiError why);
    }

    private final ArenaApi api;
    private final Mailbox mailbox;
    private final Supplier<List<Report>> outbox;
    private final Listener listener;
    private final List<Consumer<ApiError>> waiting = new ArrayList<>();
    private boolean sending;

    public Uplink(ArenaApi api, Mailbox mailbox, Supplier<List<Report>> outbox, Listener listener) {
        this.api = api;
        this.mailbox = mailbox;
        this.outbox = outbox;
        this.listener = listener;
    }

    /** @param done gets null once nothing is left, or what stopped the sending */
    public void flush(Consumer<ApiError> done) {
        waiting.add(done);
        if (!sending) next();
    }

    private void next() {
        if (outbox.get().isEmpty()) {
            finish(null);
            return;
        }
        sending = true;
        Report r = outbox.get().get(0);
        CompletableFuture<RunStatus> call = r.end ? api.endRun(r.runId)
                : api.sendResult(r.runId, r.cycle, r.won, r.bot, r.stats).thenApply(Messages.FightStatus::run);
        mailbox.expect(call, run -> {
            outbox.get().remove(r);
            try {
                listener.sent(r, run, ratedNow(r, run));
            } finally {
                next();
            }
        }, error -> {
            if (error.blocksAll()) {
                finish(error);
                return;
            }
            outbox.get().remove(r);
            try {
                listener.dropped(r, error);
            } finally {
                next();
            }
        });
    }

    private void finish(ApiError error) {
        sending = false;
        List<Consumer<ApiError>> told = new ArrayList<>(waiting);
        waiting.clear();
        for (Consumer<ApiError> w : told) w.accept(error);
    }

    /** The Rating moves once: at the 10th win, or when the Run ends before it. */
    private static boolean ratedNow(Report r, RunStatus run) {
        if (r.end) return run.wins() < RunGoal.WINS;
        return r.won ? run.wins() == RunGoal.WINS : run.losses() == RunGoal.LOSSES && run.wins() < RunGoal.WINS;
    }
}
