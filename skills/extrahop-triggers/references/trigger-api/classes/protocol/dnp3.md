---
{
  "anchor": "dnp3",
  "api_area": "trigger-api",
  "doc_kind": "class",
  "events": [
    "DNP3_REQUEST",
    "DNP3_RESPONSE"
  ],
  "examples": [],
  "methods": [
    "commitRecord(): void"
  ],
  "name": "DNP3",
  "properties": [
    "control: Number",
    "dstAddr: Number",
    "record: Object",
    "reqPayload: Buffer",
    "rspPayload: Buffer",
    "srcAddr: Number"
  ],
  "section": "protocol-and-network-data-classes",
  "source_url": "https://docs.extrahop.com/current/extrahop-trigger-api/",
  "source_version": "26.4"
}
---

### DNP3

The Distributed Network Protocol (DNP3) class enables you to store metrics and access properties on `DNP3_REQUEST` and `DNP3_RESPONSE` events.

#### Events

- **DNP3_REQUEST**: Runs on every DNP3 request processed by the device.
- **DNP3_RESPONSE**: Runs on every DNP3 response processed by the device.

#### Methods

- **commitRecord(): void**: Commits a record to the configured recordstore. Only one record is committed per trigger event, even if the

`commitRecord()`

method is called multiple times for the same event.

If this method is called without a parameter, the record contains the built-in record properties for the `DB` class, which you can see below in the `record` property description

If this method is called with a parameter, the record contains the specified custom record fields in addition to the built-in fields. You specify custom record fields as key-value pairs in the extensions object. The key is the name of the custom record field and the value is the value of the field. For more information, see [Add a custom field to a built-in record type](https://docs.extrahop.com/26.4/add-custom-field-to-records).

| Note: | Ensure that custom record field names do not duplicate the names of built-in record fields. Custom record fields with duplicate names are ignored. |
| --- | --- |

Call this method only on `DNP3_RESPONSE` events; otherwise, an error will occur.

#### Properties

- **control: Number**: The numeric code that specifies control flags for the request or response.
- **dstAddr: Number**: The address of the station that the request or response is being sent to.
- **record: Object**: The record object that can be sent to the configured recordstore through a call to

`DNP3.commitRecord()`

on a

`DNP3_RESPONSE`

event.

The default record object can contain the following properties:

- `application`
- `client`
- `clientAddr`
- `clientIsExternal`
- `clientPort`
- `control`
- `dstAddr`
- `flowId`
- `receiverIsExternal`
- `senderIsExternal`
- `server`
- `serverAddr`
- `serverIsExternal`
- `serverPort`
- `srcAddr`
- `vlan`

Access only on `DNP3_RESPONSE` events; otherwise, an error will occur.
- **reqPayload: Buffer**: A

[Buffer](#buffer)

object that contains the raw payload bytes of the request.
- **rspPayload: Buffer**: A

[Buffer](#buffer)

object that contains the raw payload bytes of the response.

Access only on `DNP3_RESPONSE` events; otherwise, an error will occur.
- **srcAddr: Number**: The address of the station that the request or response is being sent from.
