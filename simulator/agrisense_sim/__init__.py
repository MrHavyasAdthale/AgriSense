"""AgriSense field robot simulator (spec section 3.7).

Simulates the robot's soil sensor unit and pest camera unit. It talks to the
backend through exactly the same interface a real robot will use:

  soil readings : MQTT agrisense/{plot_id}/{device_id}/soil  (HTTP POST /api/readings fallback)
  images        : HTTP POST /api/devices/{device_id}/images

The field rover (part 3) arrives with feature F20.
"""
