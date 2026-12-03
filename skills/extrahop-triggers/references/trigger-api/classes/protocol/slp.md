---
{
  "anchor": "slp",
  "api_area": "trigger-api",
  "doc_kind": "class",
  "events": [
    "SLP_MESSAGE"
  ],
  "examples": [],
  "methods": [
    "commitRecord(): void"
  ],
  "name": "SLP",
  "properties": [
    "attrList: String | null",
    "functionId: Number",
    "msgType: String",
    "record: Object",
    "scopeList: String | null"
  ],
  "section": "protocol-and-network-data-classes",
  "source_url": "https://docs.extrahop.com/current/extrahop-trigger-api/",
  "source_version": "26.4"
}
---

### SLP

The `SLP` class enables you to store metrics and access properties on `SLP_MESSAGE` events.

#### Events

- **SLP_MESSAGE**: Runs on every SLP message processed by the device.

#### Methods

- **commitRecord(): void**: Commits a record to the configured recordstore. Only one record is committed per trigger event, even if the

`commitRecord()`

method is called multiple times for the same event.

If this method is called without a parameter, the record contains the built-in record properties for the `SLP` class, which you can see below in the `record` property description

If this method is called with a parameter, the record contains the specified custom record fields in addition to the built-in fields. You specify custom record fields as key-value pairs in the extensions object. The key is the name of the custom record field and the value is the value of the field. For more information, see [Add a custom field to a built-in record type](https://docs.extrahop.com/26.4/add-custom-field-to-records).

| Note: | Ensure that custom record field names do not duplicate the names of built-in record fields. Custom record fields with duplicate names are ignored. |
| --- | --- |

#### Properties

- **attrList: String | null**: The attributes for the SLP message, in a comma-separated list.
- **functionId: Number**: The numeric function ID of the SLP message, which corresponds to the message type string.
- **msgType: String**: The SLP message type string, which corresponds to the numeric function ID as shown in the following table:

| Message Type | Function ID |
| --- | --- |
| `Service Request` | `1` |
| `Service Reply` | `2` |
| `Service Registration` | `3` |
| `Service Deregister` | `4` |
| `Service Acknowledge` | `5` |
| `Attribute Request` | `6` |
| `Attribute Reply` | `7` |
| `DA Advertisement` | `8` |
| `Service Type Request` | `9` |
| `Service Type Reply` | `10` |
| `SA Advertisement` | `11` |
- **record: Object**: The record object that can be sent to the configured recordstore through a call to

`SLP.commitRecord()`

on an SLP_MESSAGE event. The default record object can contain the following properties:

- `clientIsExternal`
- `functionId`
- `msgType`
- `receiverIsExternal`
- `scopeList`
- `senderIsExternal`
- `serverIsExternal`
- **scopeList: String | null**: The scope for the SLP message, in a comma-separated list.
