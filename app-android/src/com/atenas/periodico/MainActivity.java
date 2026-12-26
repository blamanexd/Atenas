package com.atenas.periodico;

import android.app.Activity;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** Atenas: abre la edicion del dia en una ventana limpia, sin barras del navegador. */
public class MainActivity extends Activity {
    private WebView web;
    private boolean primerInicio = true;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);          // necesario para el control de letra
        s.setDomStorageEnabled(true);          // recuerda el tamano de letra elegido
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        // Sin caché: si el celular guardó la portada de ayer, no la muestra hoy.
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        // Endurecimiento: la app solo habla con el sitio HTTPS de Atenas.
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setGeolocationEnabled(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        if (Build.VERSION.SDK_INT >= 26) {
            s.setSafeBrowsingEnabled(true);
        }
        web.setWebViewClient(new WebViewClient());
        web.loadUrl("https://blamanexd.github.io/Atenas/");
    }

    @Override
    protected void onResume() {
        super.onResume();
        // Al volver de segundo plano, recarga para traer la edición del día.
        if (web != null && !primerInicio) {
            web.reload();
        }
        primerInicio = false;
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && web != null && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }
}
