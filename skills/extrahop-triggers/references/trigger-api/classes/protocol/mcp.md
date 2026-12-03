---
{
  "anchor": "mcp",
  "api_area": "trigger-api",
  "doc_kind": "class",
  "events": [
    "MCP_REQUEST",
    "MCP_RESPONSE",
    "MCP_NOTIFICATION"
  ],
  "examples": [],
  "methods": [
    "commitRecord(): void"
  ],
  "name": "MCP",
  "properties": [
    "arguments: String | Null",
    "results: String | Null",
    "clientName: String | Null",
    "clientVersion: String | Null",
    "error: String | Null",
    "errorCode: Number | Null",
    "id: String | Null",
    "isServerReq: String | Null",
    "method: String | Null",
    "promptName: String | Null",
    "protocolVersion: String | Null",
    "record: Object",
    "resourceURI: String | Null",
    "sessionId: String | Null",
    "serverName: String | Null",
    "serverVersion: String | Null",
    "toolName: String | Null",
    "taskId: String | Null"
  ],
  "section": "protocol-and-network-data-classes",
  "source_url": "https://docs.extrahop.com/current/extrahop-trigger-api/",
  "source_version": "26.4"
}
---

### MCP

The Model Context Protocol (MCP) class enables you to store metrics and access properties on `MCP_REQUEST`, `MCP_RESPONSE`, and `MCP_NOTIFICATION` events. MCP servers facilitate interactions between AI clients, such as ChatGPT, and third-party tools, such as a database. AI client applications communicate with MCP servers over the MCP protocol to request certain tasks, such as retrieving information from a database. The MCP class runs on JSON-RPC requests, responses, and notifications that have been identified as MCP traffic.

#### Events

- **MCP_REQUEST**: Runs on every MCP request processed by the device.
- **MCP_RESPONSE**: Runs on every MCP response processed by the device.
- **MCP_NOTIFICATION**: Runs on every MCP notification processed by the device.

#### Methods

- **commitRecord(): void**: Commits a record to the configured recordstore. Only one record is committed per trigger event, even if the

`commitRecord()`

method is called multiple times for the same event.

If this method is called without a parameter, the record contains the built-in record properties for the `MCP` class, which you can see below in the `record` property description

If this method is called with a parameter, the record contains the specified custom record fields in addition to the built-in fields. You specify custom record fields as key-value pairs in the extensions object. The key is the name of the custom record field and the value is the value of the field. For more information, see [Add a custom field to a built-in record type](https://docs.extrahop.com/26.4/add-custom-field-to-records).

| Note: | Ensure that custom record field names do not duplicate the names of built-in record fields. Custom record fields with duplicate names are ignored. |
| --- | --- |

#### Properties

- **arguments: String | Null**: The arguments specified in the

`params.arguments`

field of the request. If the arguments field contains more than 8 KB, the field is truncated.

Access only on `MCP_REQUEST` events; otherwise, an error will occur.
- **results: String | Null**: The result of the MCP request specified in the

`result`

field of the response. If the

`result`

field contains more than 8 KB, the field is truncated.

Access only on `MCP_RESPONSE` events; otherwise, an error will occur.
- **clientName: String | Null**: The name of the MCP client specified in the

`clientInfo`

field of the request.
- **clientVersion: String | Null**: The version of the MCP client specified in the

`clientInfo`

field of the request.
- **error: String | Null**: The error message. If the error message contains more than 8 KB, the field is truncated. If the server did not return an error message, the value is

`null`

.

Access only on `MCP_RESPONSE` events; otherwise, an error will occur.
- **errorCode: Number | Null**: The numeric code of the MCP error message. If the server did not return an error message, the value is

`null`

.

Access only on `MCP_RESPONSE` events; otherwise, an error will occur.
- **id: String | Null**: The ID of the MCP request specified in the

`id`

field.

Access only on `MCP_REQUEST` and `MCP_RESPONSE` events; otherwise, an error will occur.
- **isServerReq: String | Null**: The value is

`true`

if the request was sent by an MCP server or if the response was sent by an MCP client.
- **method: String | Null**: The name of the MCP method specified in the

`method`

field.
- **promptName: String | Null**: The name of the MCP prompt specified in the

`params.name`

field of the request. If the method is not

`prompts/get`

, the value is

`null`

.

Access only on `MCP_REQUEST` and `MCP_RESPONSE` events; otherwise, an error will occur.
- **protocolVersion: String | Null**: The version of the MCP protocol.
- **record: Object**: The record object that can be sent to the configured recordstore through a call to

`MCP.commitRecord()`

on an

`MCP_REQUEST`

,

`MCP_RESPONSE`

, or

`MCP_NOTIFICATION`

event.

The event on which the method was called determines which properties the default record object can contain as displayed in the following table:

| MCP_REQUEST | MCP_RESPONSE | MCP_NOTIFICATION |
| --- | --- | --- |
| `client` | `client` | `client` |
| `clientAddr` | `clientAddr` | `clientAddr` |
| `clientIsExternal` | `clientIsExternal` | `clientIsExternal` |
| `clientName` | `clientName` | `clientName` |
| `clientPort` | `clientPort` | `clientPort` |
| `clientVersion` | `clientVersion` | `clientVersion` |
| `flowId` | `error` | `flowId` |
| `id` | `errorCode` | `method` |
| `isServerReq` | `flowId` | `protocolVersion` |
| `method` | `id` | `server` |
| `protocolVersion` | `isServerReq` | `serverAddr` |
| `server` | `method` | `serverIsExternal` |
| `serverAddr` | `protocolVersion` | `serverName` |
| `serverIsExternal` | `server` | `serverPort` |
| `serverName` | `serverAddr` | `serverVersion` |
| `serverPort` | `serverIsExternal` | `sessionId` |
| `serverVersion` | `serverName` | `vlan` |
| `sessionId` | `serverPort` |  |
| `toolName` | `serverVersion` |  |
| `vlan` | `sessionId` |  |
|  | `toolName` |  |
|  | `vlan` |  |
- **resourceURI: String | Null**: The URI specified in the

`params.uri`

field of the request. If the method is not

`resources/read`

,

`resources/subscribe`

, or

`resources/unsubscribe`

, the value is

`null`

.

Access only on `MCP_REQUEST` and `MCP_RESPONSE` events; otherwise, an error will occur.
- **sessionId: String | Null**: The ID of the MCP session specified in the

`Mcp-Session-Id`

HTTP header.
- **serverName: String | Null**: The name of the MCP server specified in the

`serverInfo`

field of the initial response.
- **serverVersion: String | Null**: The version of the MCP server specified in the

`serverInfo`

field of the initial response.
- **toolName: String | Null**: The name of the MCP tool specified in the

`params.name`

field of the request. If the method is not

`tool/call`

, the value is

`null`

.

Access only on `MCP_REQUEST` and `MCP_RESPONSE` events; otherwise, an error will occur.
- **taskId: String | Null**: The ID of the task specified in the

`params.taskId`

field of the request. If the method is not

`tasks/get`

or

`tasks/cancel`

, the value is

`null`

.

Access only on `MCP_REQUEST` and `MCP_RESPONSE` events; otherwise, an error will occur.
