package ai.tayar.adaptive.audit;

import android.content.Context;
import android.content.Intent;
import android.os.SystemClock;
import androidx.test.espresso.accessibility.AccessibilityChecks;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.UiDevice;
import org.junit.Test;
import org.junit.runner.RunWith;

import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.matcher.ViewMatchers.isRoot;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

/** Runs Android Accessibility Test Framework on the real unauthenticated login hierarchy. */
@RunWith(AndroidJUnit4.class)
public class LoginAccessibilityTest {
    @Test
    public void loginRootPassesAccessibilityChecks() {
        final android.app.Instrumentation instrumentation = InstrumentationRegistry.getInstrumentation();
        final Context app = instrumentation.getTargetContext();
        final Intent intent = app.getPackageManager().getLaunchIntentForPackage(app.getPackageName());
        assertNotNull("Candidate app has no launch intent", intent);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        app.startActivity(intent);

        final UiDevice device = UiDevice.getInstance(instrumentation);
        // React Native may render asynchronously after the Activity resumes.
        final long deadline = SystemClock.elapsedRealtime() + 45_000;
        boolean ready = false;
        do {
            boolean continueVisible = device.hasObject(By.text("Continue")) ||
                device.hasObject(By.desc("Continue"));
            boolean googleVisible = device.hasObject(By.text("Continue with Google")) ||
                device.hasObject(By.desc("Continue with Google"));
            ready = continueVisible && googleVisible;
            if (!ready) SystemClock.sleep(250);
        } while (!ready && SystemClock.elapsedRealtime() < deadline);
        assertTrue("Login controls did not render; refusing a blank-root accessibility pass", ready);

        // No suppressions or exclusion matchers. Explicitly check the full real view hierarchy.
        AccessibilityChecks.enable().setRunChecksFromRootView(true);
        try {
            onView(isRoot()).check(AccessibilityChecks.accessibilityAssertion());
        } finally {
            AccessibilityChecks.disable();
        }
    }
}
