package ai.tayar.adaptive.audit;

import android.content.Context;
import android.content.Intent;
import android.os.SystemClock;
import androidx.test.espresso.accessibility.AccessibilityChecks;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.Direction;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.UiObject2;
import org.junit.Test;
import org.junit.runner.RunWith;

import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.matcher.ViewMatchers.isRoot;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

/** Runs Android Accessibility Test Framework on the real unauthenticated login hierarchy. */
@RunWith(AndroidJUnit4.class)
public class LoginAccessibilityTest {
    private static final int MAX_SCROLLS = 8;

    private UiObject2 visibleLabel(UiDevice device, String pkg, String label) {
        for (UiObject2 node : device.findObjects(By.pkg(pkg).text(label))) {
            if (!node.getVisibleBounds().isEmpty()) return node;
        }
        for (UiObject2 node : device.findObjects(By.pkg(pkg).desc(label))) {
            if (!node.getVisibleBounds().isEmpty()) return node;
        }
        return null;
    }

    private boolean actionVisible(UiDevice device, String pkg, String label) {
        UiObject2 node = visibleLabel(device, pkg, label);
        while (node != null && pkg.equals(node.getApplicationPackage())
                && !node.getVisibleBounds().isEmpty()) {
            if (node.isClickable() && node.isEnabled()) return true;
            node = node.getParent();
        }
        return false;
    }

    private void requireAction(UiDevice device, String pkg, String label) {
        for (int scrolls = 0; scrolls <= MAX_SCROLLS; scrolls++) {
            if (actionVisible(device, pkg, label)) return;
            if (scrolls == MAX_SCROLLS) break;
            UiObject2 scrollable = device.findObject(By.pkg(pkg).scrollable(true));
            assertNotNull("Login scroll surface not found while seeking " + label, scrollable);
            scrollable.scroll(Direction.DOWN, 0.65f);
            device.waitForIdle();
            SystemClock.sleep(250);
        }
        fail("Login action not visible and actionable after bounded scroll: " + label);
    }

    @Test
    public void loginRootPassesAccessibilityChecks() {
        final android.app.Instrumentation instrumentation = InstrumentationRegistry.getInstrumentation();
        final Context app = instrumentation.getTargetContext();
        final String pkg = app.getPackageName();
        final Intent intent = app.getPackageManager().getLaunchIntentForPackage(pkg);
        assertNotNull("Candidate app has no launch intent", intent);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        app.startActivity(intent);

        final UiDevice device = UiDevice.getInstance(instrumentation);
        // React Native may render asynchronously after the Activity resumes.
        final long deadline = SystemClock.elapsedRealtime() + 45_000;
        boolean ready = false;
        do {
            ready = visibleLabel(device, pkg, "Your exam journey starts here") != null
                    || visibleLabel(device, pkg, "Your exam journey\nstarts here") != null;
            if (!ready) SystemClock.sleep(250);
        } while (!ready && SystemClock.elapsedRealtime() < deadline);
        assertTrue("Login heading did not render; refusing a blank-root accessibility pass", ready);

        // Maestro's successful smoke flow scrolls to each login action. Smaller
        // Android viewports cannot show both initially. Check the root at each
        // actual viewport; do not suppress any ATF findings.
        AccessibilityChecks.enable().setRunChecksFromRootView(true);
        try {
            onView(isRoot()).check(AccessibilityChecks.accessibilityAssertion());
            requireAction(device, pkg, "Continue");
            onView(isRoot()).check(AccessibilityChecks.accessibilityAssertion());
            requireAction(device, pkg, "Continue with Google");
            onView(isRoot()).check(AccessibilityChecks.accessibilityAssertion());
        } finally {
            AccessibilityChecks.disable();
        }
    }
}

