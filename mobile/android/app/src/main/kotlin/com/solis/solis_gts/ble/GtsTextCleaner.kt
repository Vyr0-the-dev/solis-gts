package com.solis.solis_gts.ble

/**
 * SOLIS Turkish & Emoji Cleaner + UTE Unicode/Contact encoder.
 *
 * Replaces emojis that render as broken `□` tofu boxes on QCY Watch GTS (`RH303LDV002985`)
 * with concise readable tags, strips invisible zero-width joiners / variation selectors,
 * and optionally folds Turkish diacritics to crisp ASCII when compatibility mode is enabled.
 */
object GtsTextCleaner {
    private val emojiReplacements: List<Pair<String, String>> = listOf(
        "❤️" to "[Kalp]",
        "❤" to "[Kalp]",
        "🔥" to "[Ates]",
        "😂" to ":D",
        "🤣" to ":D",
        "😊" to ":)",
        "🙂" to ":)",
        "😍" to "<3",
        "😘" to ":*",
        "😢" to ":(",
        "😭" to ":'(",
        "😡" to ">:(",
        "👍" to "[OK]",
        "👎" to "[No]",
        "🙏" to "[Tsk]",
        "🎉" to "[Kutlama]",
        "📷" to "[Foto]",
        "📸" to "[Foto]",
        "🎥" to "[Video]",
        "📹" to "[Video]",
        "🎤" to "[Ses]",
        "🎵" to "[Muzik]",
        "📍" to "[Konum]",
        "📎" to "[Dosya]",
        "📄" to "[Belge]",
        "📞" to "[Arama]",
        "☎️" to "[Arama]",
        "✅" to "[OK]",
        "❌" to "[X]",
        "⚠️" to "[!]",
    )

    private val turkishAsciiMap: Map<Char, Char> = mapOf(
        'ç' to 'c', 'Ç' to 'C',
        'ğ' to 'g', 'Ğ' to 'G',
        'ı' to 'i', 'İ' to 'I',
        'ö' to 'o', 'Ö' to 'O',
        'ş' to 's', 'Ş' to 'S',
        'ü' to 'u', 'Ü' to 'U',
    )

    fun cleanForWatch(
        raw: String,
        enableCleaner: Boolean = true,
        asciiFoldTurkish: Boolean = true,
        maxChars: Int = 118,
    ): String {
        if (raw.isBlank()) return ""
        var text = raw.replace("\r\n", " ").replace('\n', ' ').replace('\t', ' ')

        if (enableCleaner) {
            for ((emoji, tag) in emojiReplacements) {
                if (text.contains(emoji)) {
                    text = text.replace(emoji, " $tag ")
                }
            }
        }

        val sb = StringBuilder(text.length)
        var i = 0
        while (i < text.length) {
            val cp = text.codePointAt(i)
            val charCount = Character.charCount(cp)
            i += charCount

            // Strip variation selectors, ZWJ, control characters, and non-BMP emojis
            if (cp < 32 || (cp in 0x7F..0x9F) || cp == 0x200D || cp == 0xFE0F || cp == 0x2005) {
                continue
            }
            if (cp > 0xFFFF) {
                if (enableCleaner && sb.isNotEmpty() && sb.last() != ' ') {
                    sb.append(' ')
                }
                continue
            }
            // Strip BMP dingbat/symbol emoji blocks that render as empty boxes on GTS font ROM
            if (enableCleaner && (cp in 0x2600..0x27BF || cp in 0x2300..0x23FF)) {
                continue
            }

            var ch = cp.toChar()
            if (enableCleaner && asciiFoldTurkish) {
                ch = turkishAsciiMap[ch] ?: ch
            }
            sb.append(ch)
        }

        val collapsed = sb.toString().replace(Regex("\\s+"), " ").trim()
        return if (collapsed.length > maxChars) collapsed.substring(0, maxChars) else collapsed
    }

    /**
     * Encodes a BMP string to UTF-16 Big-Endian bytes matching `GBUtils.string2unicode()`.
     */
    fun encodeUtf16Be(text: String, maxBytes: Int = 240): ByteArray {
        val out = ArrayList<Byte>(text.length * 2)
        for (ch in text) {
            val code = ch.code
            if (code < 32 || code == 8197 || (code in 127..159) || code == 9924 || code == 9748) {
                continue
            }
            if (out.size + 2 > maxBytes) break
            out.add(((code shr 8) and 0xFF).toByte())
            out.add((code and 0xFF).toByte())
        }
        return out.toByteArray()
    }

    /**
     * Encodes phone digits matching `GBUtils.int2unicode()` + `hexStringToBytessForContact()`
     * (1 byte per ASCII character, max 15 chars).
     */
    fun encodeContactPhone(phone: String): ByteArray {
        val cleaned = phone.replace(Regex("[^0-9+*#]"), "").take(15)
        return cleaned.toByteArray(Charsets.US_ASCII)
    }
}
