---
{
  "anchor": "nmf",
  "api_area": "trigger-api",
  "doc_kind": "class",
  "events": [
    "NMF_RECORD"
  ],
  "examples": [],
  "methods": [
    "commitRecord(): void"
  ],
  "name": "NMF",
  "properties": [
    "envelope: Buffer",
    "wireSize: Number",
    "mode: Number",
    "via: String",
    "version: String"
  ],
  "section": "protocol-and-network-data-classes",
  "source_url": "https://docs.extrahop.com/current/extrahop-trigger-api/",
  "source_version": "26.4"
}
---

### NMF

The NET Message Framing Protocol (NMF) class enables you to store metrics and access properties on `NMF_RECORD` events.

#### Events

- **NMF_RECORD**: Runs on every NMF record processed by the device.

#### Methods

- **commitRecord(): void**: Commits a record to the configured recordstore. Only one record is committed per trigger event, even if the

`commitRecord()`

method is called multiple times for the same event.

If this method is called without a parameter, the record contains the built-in record properties for the `NMF` class, which you can see below in the `record` property description

If this method is called with a parameter, the record contains the specified custom record fields in addition to the built-in fields. You specify custom record fields as key-value pairs in the extensions object. The key is the name of the custom record field and the value is the value of the field. For more information, see [Add a custom field to a built-in record type](https://docs.extrahop.com/26.4/add-custom-field-to-records).

| Note: | Ensure that custom record field names do not duplicate the names of built-in record fields. Custom record fields with duplicate names are ignored. |
| --- | --- |

#### Properties

- **envelope: Buffer**: The

[Buffer](#buffer)

object that contains the payload bytes of the message.
- **wireSize: Number**: The length of the raw record as it was observed, expressed in bytes. If the record is compressed, this property reflects the length of the compressed record.
- **mode: Number**: The numeric code for the communication mode. The following codes are valid:

| Code | Description |
| --- | --- |
| `1` | Singleton-Unsized |
| `2` | Duplex |
| `3` | Simplex |
| `4` | Singleton-Sized |
- **via: String**: The URI that subsequent messages will be sent to.
- **version: String**: The version of the NMF protocol.
