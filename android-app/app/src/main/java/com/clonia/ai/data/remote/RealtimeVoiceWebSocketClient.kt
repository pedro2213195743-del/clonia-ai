package com.clonia.ai.data.remote

import okhttp3.*
import org.json.JSONObject

/**
 * Cliente WebSocket bidireccional para conversaciones de voz en tiempo real (Fase 5 - Sección 16).
 * Soporta interrupción natural, silenciamiento de micrófono y resumen automático al cerrar sesión.
 */
class RealtimeVoiceWebSocketClient(
    private val okHttpClient: OkHttpClient,
    private val wsBaseUrl: String
) {
    private var webSocket: WebSocket? = null

    fun connect(
        cloneId: String,
        jwtToken: String,
        onEvent: (eventType: String, payload: JSONObject) -> Unit
    ) {
        val request = Request.Builder()
            .url("$wsBaseUrl/ws/v1/realtime-voice/$cloneId?token=$jwtToken")
            .build()
        webSocket = okHttpClient.newWebSocket(request, object : WebSocketListener() {
            override fun onMessage(webSocket: WebSocket, text: String) {
                val json = JSONObject(text)
                onEvent(json.optString("event", "unknown"), json)
            }
        })
    }

    fun sendSpokenUtterance(transcript: String) {
        val msg = JSONObject().put("type", "utterance").put("text", transcript)
        webSocket?.send(msg.toString())
    }

    fun sendNaturalInterrupt() {
        webSocket?.send(JSONObject().put("type", "interrupt").toString())
    }

    fun setMicrophoneMuted(muted: Boolean) {
        webSocket?.send(JSONObject().put("type", "mute").put("muted", muted).toString())
    }

    fun endSessionWithSummary() {
        webSocket?.send(JSONObject().put("type", "end_session").toString())
    }
}
