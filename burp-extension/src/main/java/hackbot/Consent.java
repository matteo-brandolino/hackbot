package hackbot;

import burp.api.montoya.MontoyaApi;
import burp.api.montoya.persistence.Preferences;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BooleanSupplier;
import javax.swing.JOptionPane;
import javax.swing.SwingUtilities;

/** Asks the Burp user before any traffic leaves Burp. */
final class Consent implements BooleanSupplier {
    private static final String ALWAYS = "hackbot.always-allow";
    private static final String[] CHOICES = {"Allow", "Always Allow", "Deny"};

    private final MontoyaApi api;
    private final Preferences preferences;
    private volatile boolean allowed;

    Consent(MontoyaApi api) {
        this.api = api;
        this.preferences = api.persistence().preferences();
        this.allowed = Boolean.TRUE.equals(preferences.getBoolean(ALWAYS));
    }

    /** Blocks until the user answers. Closing the dialog is a denial. */
    @Override
    public boolean getAsBoolean() {
        return allowed || ask();
    }

    void revoke() {
        allowed = false;
        preferences.deleteBoolean(ALWAYS);
    }

    private synchronized boolean ask() {
        if (allowed) {
            return true; // answered while this request was queuing
        }
        AtomicInteger answer = new AtomicInteger(JOptionPane.CLOSED_OPTION);
        try {
            SwingUtilities.invokeAndWait(() -> answer.set(JOptionPane.showOptionDialog(
                    api.userInterface().swingUtils().suiteFrame(),
                    "HackBot wants to read the whole proxy HTTP history of this project,\n"
                            + "including cookies and credentials.\n\n"
                            + "Allow lasts until Burp closes. To take it back, use the HackBot menu.",
                    "HackBot Bridge",
                    JOptionPane.DEFAULT_OPTION,
                    JOptionPane.QUESTION_MESSAGE,
                    null,
                    CHOICES,
                    CHOICES[2])));
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            return false;
        } catch (Exception error) {
            api.logging().logToError("Could not ask for consent", error);
            return false;
        }
        if (answer.get() == 1) {
            preferences.setBoolean(ALWAYS, true);
        }
        allowed = answer.get() == 0 || answer.get() == 1;
        return allowed;
    }
}
