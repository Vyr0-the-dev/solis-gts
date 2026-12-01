package com.solis.solis_gts.smart

import android.content.Context
import android.provider.ContactsContract

/**
 * Reads real Android device contacts (name + phone number) for QCY Watch GTS
 * 99-contact phonebook (`37 FB`) and Emergency SOS (`37 AC`).
 */
object NativeContactsHelper {
    fun loadDeviceContacts(context: Context, limit: Int = 300): List<Map<String, String>> {
        val seen = LinkedHashSet<String>()
        val results = ArrayList<Map<String, String>>()
        val projection = arrayOf(
            ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
            ContactsContract.CommonDataKinds.Phone.NUMBER,
        )
        val cursor = context.contentResolver.query(
            ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
            projection,
            null,
            null,
            "${ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME} ASC",
        ) ?: return emptyList()

        cursor.use { c ->
            val nameIdx = c.getColumnIndex(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME)
            val numIdx = c.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NUMBER)
            while (c.moveToNext() && results.size < limit) {
                val name = c.getString(nameIdx)?.trim().orEmpty()
                val rawPhone = c.getString(numIdx)?.trim().orEmpty()
                val normalized = rawPhone.replace(Regex("[^0-9+*#]"), "")
                if (name.isEmpty() || normalized.length < 3) continue
                val key = "$name|$normalized"
                if (seen.add(key)) {
                    results.add(mapOf("name" to name, "phone" to normalized))
                }
            }
        }
        return results
    }
}
