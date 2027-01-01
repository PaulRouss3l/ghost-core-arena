package com.ghostcorearena.net;

import java.util.Queue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.function.Consumer;

/** Brings the server's answers back to the game's thread, in the order they come. */
public final class Mailbox {
    private final Queue<Runnable> answers = new ConcurrentLinkedQueue<>();
    private final Consumer<RuntimeException> onBug;

    /** @param onBug told when the code that reads an answer throws */
    public Mailbox(Consumer<RuntimeException> onBug) {
        this.onBug = onBug;
    }

    /** One of the two runs later, inside {@link #open}. */
    public <T> void expect(CompletableFuture<T> call, Consumer<? super T> ok, Consumer<ApiError> failed) {
        call.whenComplete((answer, error) -> answers.add(() -> {
            if (error == null) ok.accept(answer);
            else failed.accept(ApiError.of(error));
        }));
    }

    /** Call on the game's thread. */
    public void open() {
        for (Runnable r = answers.poll(); r != null; r = answers.poll()) {
            try {
                r.run();
            } catch (RuntimeException e) {
                onBug.accept(e);
            }
        }
    }
}
