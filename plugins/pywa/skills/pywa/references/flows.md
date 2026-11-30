# WhatsApp Flows

A Flow is a multi-screen form shown inside WhatsApp. Build the JSON with the classes in `pywa.types.flows`, upload it,
send it with a `FlowButton`, and read the answer. **Static** Flows need no server. **Dynamic** Flows call an endpoint of
yours and need an encryption key. Creating and managing Flows needs `waba_id` on the client.

```python
from pywa import WhatsApp, types
from pywa.types.flows import *

flow = FlowJSON(
    version=7.0,
    screens=[
        Screen(
            id="NEWSLETTER",
            title="Subscribe",
            terminal=True,
            layout=Layout(
                children=[
                    full_name := TextInput(
                        name="full_name",
                        label="Full Name",
                        input_type=InputType.TEXT,
                        required=True,
                    ),
                    Footer(
                        label="Subscribe",
                        on_click_action=CompleteAction(
                            payload={"full_name": full_name.ref}
                        ),
                    ),
                ]
            ),
        )
    ],
)

wa = WhatsApp(phone_id=..., token=..., waba_id=...)
created = wa.create_flow(name="Newsletter", categories=[types.FlowCategory.SURVEY])
res = wa.update_flow_json(
    flow_id=created.id, flow_json=flow
)  # FlowJSON, dict, JSON str, Path or file
if not res:
    for error in res.validation_errors:
        print(error)
# wa.publish_flow(created.id) when ready; `flow.to_json()` gives the raw JSON
```

Send it as a button on a message. An unpublished Flow needs `mode=FlowStatus.DRAFT`:

```python
wa.send_message(
    to="972501234567",
    text="Finish your sign up",
    buttons=types.FlowButton(
        title="Sign up",
        flow_id=created.id,
        mode=types.FlowStatus.DRAFT,
        flow_action_type=types.FlowActionType.NAVIGATE,
        flow_action_screen="NEWSLETTER",
    ),
)


@wa.on_flow_completion
def done(_: WhatsApp, flow: types.FlowCompletion):
    print(
        flow.from_user.name, flow.response
    )  # `response` is the CompleteAction payload
    # photos and documents: flow.get_media(types.Image, key="profile_pic").download()
```

## Dynamic Flows

1. Use `DataExchangeAction` on buttons, give `FlowJSON` a `data_api_version="3.0"` and a `routing_model`
   (`{"SIGN_IN": ["SIGN_UP"], ...}`), and tell WhatsApp where to call:
   `wa.update_flow_metadata(flow_id=..., endpoint_uri="https://your-server.com/flow")`.
2. Meta encrypts every request, so you need an RSA key pair: `openssl genrsa -des3 -out private.pem 2048`, then
   `openssl rsa -in private.pem -outform PEM -pubout -out public.pem`. Upload the public key once with
   `wa.set_business_public_key(open("public.pem").read())` and give the private one to the client:
   `WhatsApp(..., business_private_key=open("private.pem").read())` (plus `business_private_key_password=` if it has one).
   Install `pywa[cryptography]`. **`@wa.on_flow_request` raises `ValueError` when no private key is available.**
3. Handle requests on the endpoint path:

```python
@wa.on_flow_request("/signin")
def signin(_: WhatsApp, req: types.FlowRequest): ...


@signin.on_init
def on_init(_: WhatsApp, req: types.FlowRequest):
    return req.respond(screen="SIGN_IN", data={"welcome": "Hi!"})


@signin.on_data_exchange(screen="SIGN_IN")
def on_sign_in(_: WhatsApp, req: types.FlowRequest):
    if req.data["password"] != "...":
        return req.respond(screen="SIGN_IN", error_message="Wrong password")
    return req.respond(close_flow=True)
```

`on_back` handles the back button. Flow requests are signature-checked with the client's `app_secret` (override per endpoint with `app_secret=`).

On Pywa Cloud the endpoint URL is set from the dashboard's Flows tab and the key can be created there; it reaches the bot
as `PYWA_BUSINESS_PRIVATE_KEY` (see the `pywa-cloud` skill and https://docs.pywa.cloud/guides/whatsapp-flows.md).

Components not shown (`Dropdown`, `RadioButtonsGroup`, `DatePicker`, `PhotoPicker`, `If`, `Switch`, ...) have classes of the
same names. The `05-loan-application-flow` example (`uv run pywa new examples`) is a complete working reference.
