package org.eeg.eegmeditation;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Insets;
import android.os.Build;
import android.view.View;
import android.view.WindowInsets;

/**
 * Keeps the app between the system bars, as it was laid out before edge-to-edge: from target SDK 35 Android 15+ draws
 * an app under the status and navigation bars and the display cutout, and the SDL view knows nothing of insets.
 * Padding the content view shrinks the SDL surface, so the Kivy window is the area between the bars.
 */
public final class SystemBars {
    private SystemBars() {
    }

    public static void fit(final Activity activity) {
        if (Build.VERSION.SDK_INT < 35) {
            return;  // below Android 15 the system keeps the app between the bars itself
        }
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                View content = activity.findViewById(android.R.id.content);
                content.setBackgroundColor(Color.BLACK);
                content.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
                    @Override
                    public WindowInsets onApplyWindowInsets(View view, WindowInsets insets) {
                        Insets bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                        view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                        return WindowInsets.CONSUMED;
                    }
                });
                content.requestApplyInsets();
            }
        });
    }
}
