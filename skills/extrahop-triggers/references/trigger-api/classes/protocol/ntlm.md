---
{
  "anchor": "ntlm",
  "api_area": "trigger-api",
  "doc_kind": "class",
  "events": [
    "NTLM_MESSAGE"
  ],
  "examples": [],
  "methods": [
    "commitRecord(): void"
  ],
  "name": "NTLM",
  "properties": [
    "containsMIC: Boolean",
    "challenge: String",
    "domain: String",
    "flags: Number",
    "msgType: String",
    "ntlm2RspAVPairs: Array",
    "record: Object",
    "rspVersion: String",
    "user: String",
    "windowsVersion: String",
    "workstation: String"
  ],
  "section": "protocol-and-network-data-classes",
  "source_url": "https://docs.extrahop.com/current/extrahop-trigger-api/",
  "source_version": "26.4"
}
---

### NTLM

The `NTLM` class enables you to store metrics and access properties on `NTLM_MESSAGE` events.

#### Events

- **NTLM_MESSAGE**: Runs on every NTLM message processed by the device.

#### Methods

- **commitRecord(): void**: Commits a record to the configured recordstore. Only one record is committed per trigger event, even if the

`commitRecord()`

method is called multiple times for the same event.

If this method is called without a parameter, the record contains the built-in record properties for the `NTLM` class, which you can see below in the `record` property description

If this method is called with a parameter, the record contains the specified custom record fields in addition to the built-in fields. You specify custom record fields as key-value pairs in the extensions object. The key is the name of the custom record field and the value is the value of the field. For more information, see [Add a custom field to a built-in record type](https://docs.extrahop.com/26.4/add-custom-field-to-records).

| Note: | Ensure that custom record field names do not duplicate the names of built-in record fields. Custom record fields with duplicate names are ignored. |
| --- | --- |

#### Properties

- **containsMIC: Boolean**: The value is true if the message includes a Message Integrity Code (MIC) that ensures that the message has not been tampered with.
- **challenge: String**: The hexadecimal-encoded challenge hash string.
- **domain: String**: The client domain name included in the challenge hash calculation.
- **flags: Number**: The bitwise OR of the NTLM negotiate flags. For more information, see the

[NTLM documentation](https://docs.microsoft.com/en-us/openspecs/windows_protocols/ms-nlmp/99d90ff4-957f-4c8a-80e4-5bfe5a9a9832)

on the Microsoft website.
- **msgType: String**: The type of NTLM message. The following message types are valid:

- `NTLM_AUTH`
- `NTLM_CHALLENGE`
- `NTLM_NEGOTIATE`
- **ntlm2RspAVPairs: Array**: An array of objects that contain NTLM attribute-value pairs. For more information, see the

[NTLM documentation](https://docs.microsoft.com/en-us/openspecs/windows_protocols/ms-nlmp/83f5e789-660d-4781-8491-5f8c6641f75e)

on the Microsoft website.
- **record: Object**: The record object that can be sent to the configured recordstore through a call to

`NTLM.commitRecord()`

on a

`NTLM_MESSAGE`

event.

The default record object can contain the following properties:

- `challenge`
- `clientIsExternal`
- `domain`
- `flags`
- `l7proto`
- `msgType`
- `proto`
- `receiverAddr`
- `receiverIsExternal`
- `receiverPort`
- `senderAddr`
- `senderIsExternal`
- `senderPort`
- `serverIsExternal`
- `user`
- `windowsVersion`
- `workstation`
- **rspVersion: String**: The version of NTLM implemented in the NTLM_AUTH response. The value is

`null`

for non-authentication messages. The following versions are valid:

- `LM`
- `NTLMv1`
- `NTLMv2`
- **user: String**: The client username included in the challenge hash calculation.
- **windowsVersion: String**: The version of Windows running on the client included in the challenge hash calculation.
- **workstation: String**: The name of the client workstation included in the challenge hash calculation.
