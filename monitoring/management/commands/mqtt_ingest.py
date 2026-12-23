from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from django.utils import timezone

import paho.mqtt.client as mqtt

from monitoring.mqtt import SUBSCRIBE_FILTER, MqttMessageError, handle_message


class Command(BaseCommand):
    help = (
        "Listen to the MQTT broker and store readings from MQTT devices. "
        "Runs until stopped (Ctrl+C); run it as a systemd service in production."
    )

    def add_arguments(self, parser):
        parser.add_argument("--host", default=settings.MQTT_HOST)
        parser.add_argument("--port", type=int, default=settings.MQTT_PORT)
        parser.add_argument("--username", default=settings.MQTT_USERNAME)
        parser.add_argument("--password", default=settings.MQTT_PASSWORD)
        parser.add_argument(
            "--ca-certs", default=settings.MQTT_CA_CERTS,
            help="CA file for TLS. When set, the connection uses TLS (use port 8883).",
        )

    def handle(self, *args, **options):
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="smec-ingest")
        if options["username"]:
            client.username_pw_set(options["username"], options["password"])
        if options["ca_certs"]:
            client.tls_set(ca_certs=options["ca_certs"])
        client.on_connect = self.on_connect
        client.on_message = self.on_message
        try:
            client.connect(options["host"], options["port"], keepalive=60)
        except OSError as exc:
            raise CommandError(f"Cannot connect to the broker: {exc}") from exc
        self.stdout.write(f"Listening on {options['host']}:{options['port']} for {SUBSCRIBE_FILTER}")
        try:
            client.loop_forever()
        except KeyboardInterrupt:
            client.disconnect()
            self.stdout.write("Stopped.")

    def on_connect(self, client, userdata, flags, reason_code, properties):
        # Subscribing here means every reconnect subscribes again.
        if reason_code.is_failure:
            self.stderr.write(f"Broker refused the connection: {reason_code}")
            return
        client.subscribe(SUBSCRIBE_FILTER, qos=1)

    def on_message(self, client, userdata, message):
        # A long-running process must not reuse a database connection that the server closed.
        close_old_connections()
        try:
            result = handle_message(message.topic, message.payload)
        except MqttMessageError as exc:
            self.stderr.write(f"{timezone.now():%H:%M:%S} {exc}")
            return
        self.stdout.write(
            f"{timezone.now():%H:%M:%S} {message.topic}: accepted {result['accepted']} "
            f"of {result['received']}, rejected {len(result['rejected'])}"
        )
