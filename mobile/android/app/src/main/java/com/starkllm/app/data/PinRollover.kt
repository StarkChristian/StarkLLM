package com.starkllm.app.data

/**
 * The certificate fingerprints one link accepts: [pin] (the PC's current certificate) and, while the PC has announced
 * its next certificate, [nextPin]. The link's id stays the same when they change (LinkStore).
 */
data class Pins(val pin: String, val nextPin: String? = null) {
    /** a certificate whose fingerprint is pin or nextPin is the paired PC; any other is another device */
    fun accepts(fingerprint: String?): Boolean = fingerprint != null && (fingerprint == pin || fingerprint == nextPin)
}

/**
 * How the phone takes the PC's next certificate without pairing again (desktop/pin-rollover.js). The rules and the cases
 * are in desktop/test/fixtures/pin-rollover.json, which PinRolloverTest reads as it is.
 */
object PinRollover {
    /** the ready mark: on hello, while the phone holds a nextPin, it sends it here */
    const val HEADER = "X-StarkLLM-Next-Pin"

    private val FINGERPRINT = Regex("^[A-Za-z0-9_-]{43}$")

    /** 43 characters of base64url (SHA-256 without padding), like f= in the QR code */
    fun valid(fingerprint: String?): Boolean = fingerprint != null && FINGERPRINT.matches(fingerprint)

    /**
     * A hello answered over a connection that passed [Pins.pin]: a valid next_pin that differs from pin becomes nextPin
     * (a newer one replaces an older one); one equal to pin, or not valid, changes nothing; none withdraws nextPin.
     * pin_switch is information only: the phone never decides by its own clock.
     */
    fun afterHello(pins: Pins, nextPin: String?): Pins = when {
        nextPin == null -> pins.copy(nextPin = null)
        !valid(nextPin) || nextPin == pins.pin -> pins
        else -> pins.copy(nextPin = nextPin)
    }

    /**
     * A hello over a connection that passed [Pins.nextPin]: answered 200 with the phone's token, nextPin becomes the pin.
     * A certificate match alone, or any other answer ([code] null: none came), promotes nothing.
     */
    fun afterNext(pins: Pins, certificate: String, code: Int?, withToken: Boolean): Pins =
        if (pins.nextPin != null && certificate == pins.nextPin && code == 200 && withToken) Pins(pins.nextPin) else pins

    /** What a hello answered 200 changes, by the certificate it came over ([seen]) */
    fun afterAnswer(pins: Pins, seen: String, code: Int, withToken: Boolean, hello: Hello): Pins = when (seen) {
        pins.pin -> if (code == 200) afterHello(pins, hello.nextPin) else pins
        else -> afterNext(pins, seen, code, withToken)
    }

    /** the value of [HEADER] on hello, or none */
    fun readyHeader(pins: Pins): String? = pins.nextPin
}
