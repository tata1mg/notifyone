<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/tata1mg/notifyone/master/media/logo.png">
    <img src="https://raw.githubusercontent.com/tata1mg/notifyone/master/media/logo.png" width="300" alt="Logo"/>
  </picture>
</div>
<h1 align="center">An open-source, event-based notification system for everyone</h1>
<div align="center">
The ultimate solution for a scalable, multi-channel notification system
</div>

## ⭐️ Why NotifyOne?

NotifyOne provides an event driven notification system that exposes a unified API to trigger multi channel notifications including Email, Sms, Push, Whatsapp and Slack.

It lets you define an event in the system and configure different channels of notifications for that event.

## ✨ Features
- Event-based notification system.
- Low, medium, high, and critical priorities for the events to make sure important notifications are prioritized in the system.
- Built upon open-source tech stack.
- Supports all the important channels for notifications - email, sms, push, WhatsApp, Slack and VoIP (**VoIP to be supported in future releases**).
- Highly scalable. Decoupled components for different tasks (gateway, rendering, and operator integration are decoupled which enables it to scale different components differently based on need).
- Easy to set up and integrate - ideal for both stand-alone and container-based deployments
- Equipped with CMS for creating advanced templates (Uses Jinja2 as templating engine) and reporting. (**WIP - to be released in future releases**)
- Highly configurable - Add/Remove operators(service providers) for different channels with ease, change priority between operators, define custom priority logic to handle rare business use cases, all this with just a few clicks.
- Fault-tolerant - usages queuing as and when needed for a fault-tolerant architecture. Provides automatic switching between different operators for a channel based on their performance.

## :ballot_box_with_check: Providers Supported
Currently, we support below list of providers for different channels. More providers will be added with the future releases.

If you wish to have a provider for a channel that is not in the list, feel free to integrate it and raise a PR.
#### :envelope: EMAIL
- [x] SparkPost
- [x] AWS SES

#### :memo: SMS
- [x] SMS Country
- [x] Plivo
- [x] AWS SNS

#### :iphone: PUSH
- [x] FCM

#### :pager: WhatsApp
- [x] Interakt

#### :speech_balloon: Slack
- [x] Slack app (bot token)

## The Architecture
NotifyOne uses a highly scalable, fault-tolerant architecture. It runs as a group of services that, combined together, work for the best performance.

NotifyOne has been architected keeping in mind the actual production load and deployment strategies. The components have been decoupled keeping in mind the tasks they perform and their scaling needs.

The NotifyOne system has been seen as an integration of it's four core components - 

1. [Gateway](https://github.com/tata1mg/notifyone-gateway) - This is a light-weight components that exposes APIs for sending notifications and retriving notification statuses. It works as a single point of contact to the NotifyOne system for the outside world. 
2. [Core](https://github.com/tata1mg/notifyone-core) - This is where the actual magic happens. Core component is responsible for `app` and `event` management, `template` creation and editing, `template` rendering, routing notification request for a channel to the designated handler, logging notification request etc. It also servers as the backend service to the NotifyOne CMS (Admin Panel)  
3. [Handlers](https://github.com/tata1mg/notifyone-handler) - This component provides integrations with the actual operator gateways like Plivo and SmsCountry for sms, SparkPost and SES for email etc. This component supports multi channel deployment which means handle for each channel can also be deployed as a seprate service. Please refer to the service documentation for more detils.  
4. CMS - (**WIP**) This is admin panel of our NotifyOne system. It provides event and app management, template management, operator and priority logic configurations, analytics and reporting. This component is currently under development and will be released soon in futre releases.

#### # architecture diagram 

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/tata1mg/notifyone/master/media/architecture.png">
    <img src="https://raw.githubusercontent.com/tata1mg/notifyone/master/media/architecture.png" width="1000" alt="Logo"/>
  </picture>
</div>

- The architecture makes it easy to introduce a new channel or integrate with new providers.
- Gateway, Core and Handlers can be scaled independently based on needs.

## 🚀 Getting Started
#### Tools & Technologies you need before getting started 
- Postgres DB
- Redis
- AWS SQS
- AWS S3

The NotifyOne repository itself does not contain any code and implementations for all the components can be found in their respective repositories.

### Quick try-out ?
Run the whole stack on your machine with Docker Compose. It needs Docker with Compose 2.17 or later.

```bash
git clone --recurse-submodules https://github.com/tata1mg/notifyone.git
cd notifyone
docker compose up --build -d
```

| Service | Address |
|---|---|
| Dashboard | http://localhost:8000 |
| Gateway (send and track notifications) | http://localhost:9401/swagger/ |
| Core (apps, events, providers) | http://localhost:9402/swagger/ |
| Handler | http://localhost:9403 |
| Mailpit (inbox for test emails) | http://localhost:8025 |

The quick start loads a sample app, `demo_shop`, with two emails built from shared components. Within a minute:
- http://localhost:8025 shows both emails, delivered.
- In the dashboard, Events > Email Components lists the header, footer, styles and price summary. Edit one and preview it to see every email that uses it.
- Events > Templates > Email opens the emails themselves.

Start with `SAMPLES=0 docker compose up --build -d` for an empty install. The files are in `samples/`.

To set up your own provider, with no mail account:
1. In the dashboard, add a provider: channel Email, provider SMTP, host `mailpit`, port `1025`, security `none`.
2. Open the provider again and use "Send test email". It appears in Mailpit at http://localhost:8025.

For real delivery, enter your own SMTP server instead.

### Email templates

Write email templates in [MJML](https://documentation.mjml.io) for layouts that work across mail clients and phones, or in plain HTML. Both take Jinja, such as `{{ name }}` and `{% for item in items %}`. Preview shows exactly what will be sent.

A part shared by several emails, such as a footer, is a component. Create and edit them in the dashboard under Events > Email Components, and use them with `{% include "footer" %}`. A component sees the email's data and anything the email sets before including it.

### Slack

1. [Create a Slack app](https://api.slack.com/apps), give its bot the `chat:write` scope, install it to your workspace and copy the bot token (`xoxb-...`). Add `chat:write.public` to post to public channels without being invited. Private channels always need an invite.
2. In the dashboard, add a provider: channel Slack, with that token. "Send test message" checks it.
3. Create an event with a Slack template: the message text, or a JSON object with [blocks](https://docs.slack.dev/block-kit/), both with Jinja. In a JSON template, each text is filled in on its own, so quotes in the data are safe.
4. Name the channel or user in each request: `"to": {"slack": ["#orders"]}`.

To send a notification:
1. Add a provider. The first one of a channel becomes its default, and the Handler picks it up within 30 seconds.
2. Create an app and an event.
3. Call `send-notification` on the Gateway.

Stop the stack with `docker compose down`. Add `-v` to also delete the database.

The queues and storage are emulated, and the settings are in `docker/config/`. This setup is for trying NotifyOne out, not for production. Behind a TLS-inspecting proxy, set `CA_BUNDLE` to a PEM file holding its root certificate.

### Production like deployment?
- Clone the [NotifyOne](https://github.com/tata1mg/notifyone) project
  - `git clone https://github.com/tata1mg/notifyone.git`
- `cd` to notifyone directory
  - `cd notifyone`
- Components are available as git submodule in the notifyone repo. So we need to `init` and `update` the submodules-
  - `git submodule init`
  - `git submodule update`
- Deploy the Gateway, Core and Handlers components as per your preference (help on how to deploy can be found in respective repositories README.md)
- Create test App and Event - Use APIs exposed in Core service to create a test App and Event
- Trigger notification - use the Gateway's "send-notification" API to trigger notifications for the test Event created in step 2.

## Contribution guidelines
Please refer to our [Contribution Guidlines](https://github.com/tata1mg/notifyone/blob/master/CONTRIBUTING.md) before for more details.

## License
This project is licensed under the
[Apache-2.0](https://github.com/tata1mg/notifyone/blob/master/LICENSE) License.