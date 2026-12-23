import datetime

from django.core.management.base import BaseCommand

from ai.analytics import backtest_mape, forecast_hours, current_hour_start, machines_with_energy, upsert_forecasts


class Command(BaseCommand):
    help = (
        "Forecast the next --hours of energy use for each machine and store it. "
        "--backtest N also prints how accurate the method was over the last N days. Run it hourly."
    )

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=24, help="Forecast horizon in hours (at most 168).")
        parser.add_argument("--backtest", type=int, default=0, help="Days of past data to test accuracy on.")

    def handle(self, *args, **options):
        horizon = min(max(options["hours"], 1), 168)
        now_hour = current_hour_start() + datetime.timedelta(hours=1)  # first hour not yet measured
        total = 0
        for machine in machines_with_energy():
            rows = forecast_hours(machine, now_hour, horizon)
            upsert_forecasts(rows)
            total += len(rows)
            if options["backtest"]:
                start = now_hour - datetime.timedelta(days=options["backtest"])
                mape = backtest_mape(machine, start, now_hour)
                shown = "not enough history" if mape is None else f"{mape}%"
                self.stdout.write(f"{machine.name}: mean error over the last {options['backtest']} days {shown}")
        self.stdout.write(f"Stored {total} forecast hour(s) from {now_hour:%Y-%m-%d %H:%M} UTC.")
