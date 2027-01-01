package com.ghostcorearena.ui;

import java.util.function.Consumer;

import com.fs.starfarer.api.campaign.BaseCustomDialogDelegate;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.ui.CustomPanelAPI;
import com.fs.starfarer.api.ui.TextFieldAPI;
import com.fs.starfarer.api.ui.TooltipMakerAPI;

/** Asks for the name that other players will see. The server checks it. */
public final class NameDialog extends BaseCustomDialogDelegate {
    private static final float WIDTH = 460f;
    private static final float HEIGHT = 120f;
    private static final int MAX_LENGTH = 20;

    private final String suggestion;
    private final Consumer<String> onName;
    private final Runnable onCancel;
    private TextFieldAPI field;

    private NameDialog(String suggestion, Consumer<String> onName, Runnable onCancel) {
        this.suggestion = suggestion;
        this.onName = onName;
        this.onCancel = onCancel;
    }

    public static void show(InteractionDialogAPI dialog, String suggestion, Consumer<String> onName, Runnable onCancel) {
        dialog.showCustomDialog(WIDTH, HEIGHT, new NameDialog(suggestion, onName, onCancel));
    }

    @Override
    public void createCustomDialog(CustomPanelAPI panel, CustomDialogCallback callback) {
        TooltipMakerAPI ui = panel.createUIElement(WIDTH, HEIGHT, false);
        ui.addPara("Your name in the Arena. Other players see it when they meet your fleets and on the Ladder. It has "
                + "3 to 20 letters, digits or spaces.", 0f);
        field = ui.addTextField(300f, 12f);
        field.setMaxChars(MAX_LENGTH);
        field.setText(suggestion.length() > MAX_LENGTH ? suggestion.substring(0, MAX_LENGTH) : suggestion);
        field.grabFocus();
        panel.addUIElement(ui).inTL(0f, 0f);
    }

    @Override public boolean hasCancelButton() { return true; }
    @Override public String getConfirmText() { return "Confirm"; }
    @Override public String getCancelText() { return "Cancel"; }
    @Override public void customDialogConfirm() { onName.accept(field.getText().trim()); }
    @Override public void customDialogCancel() { onCancel.run(); }
}
