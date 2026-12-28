package io.example.securitydemo;

import android.app.Activity;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import io.adjoe.protections.SecuritySdk;

/** Small native consumer; it deliberately uses no Flutter embedding. */
public class MainActivity extends Activity {
    private SecuritySdk sdk;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        sdk = new SecuritySdk(getApplicationContext());
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        TextView output = new TextView(this);
        output.setText("Prototipo: inicializa antes de consultar.");
        Button initialize = new Button(this);
        initialize.setText("Inicializar");
        initialize.setOnClickListener(v -> output.setText(sdk.initialize(null, null).toString()));
        Button signals = new Button(this);
        signals.setText("Recoger señales");
        signals.setOnClickListener(v -> {
            try { output.setText(sdk.collectSignals().toString()); }
            catch (IllegalStateException e) { output.setText(e.getMessage()); }
        });
        Button integrity = new Button(this);
        integrity.setText("Verificar integridad");
        integrity.setOnClickListener(v -> {
            try { output.setText(sdk.verifyIntegrity().toString()); }
            catch (IllegalStateException e) { output.setText(e.getMessage()); }
        });
        layout.addView(initialize);
        layout.addView(signals);
        layout.addView(integrity);
        layout.addView(output);
        setContentView(layout);
    }

    @Override protected void onDestroy() {
        if (sdk != null) sdk.close();
        super.onDestroy();
    }
}
