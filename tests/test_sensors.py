import unittest

from edge.greenhouse.sensors import soil_moisture_pct, temperature_c

class SensorCalibrationTests(unittest.TestCase):
    def test_nominal_thermistor_adc_reads_25_c(self):
        self.assertAlmostEqual(temperature_c(0.5), 25.0, places=2)

    def test_steinhart_hart_coefficients_calculate_temperature(self):
        temperature = temperature_c(
            1 / 3,
            steinhart_hart_a=0.001129148,
            steinhart_hart_b=0.000234125,
            steinhart_hart_c=8.76741e-8,
        )

        self.assertAlmostEqual(temperature, 9.90, places=2)

    def test_temperature_rejects_adc_endpoints(self):
        for value in (0.0, 1.0):
            with self.subTest(value=value), self.assertRaises(ValueError):
                temperature_c(value)

    def test_temperature_rejects_non_finite_calibration(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            temperature_c(0.5, steinhart_hart_a=float("nan"))

    def test_temperature_rejects_invalid_coefficients(self):
        with self.assertRaisesRegex(ValueError, "invalid temperature"):
            temperature_c(
                0.5,
                steinhart_hart_a=0,
                steinhart_hart_b=0,
                steinhart_hart_c=0,
            )

    def test_soil_calibration_maps_dry_and_wet_endpoints(self):
        self.assertEqual(soil_moisture_pct(0.90), 0)
        self.assertEqual(soil_moisture_pct(0.50), 100)

    def test_soil_calibration_clamps_out_of_range_readings(self):
        self.assertEqual(soil_moisture_pct(1.0), 0)
        self.assertEqual(soil_moisture_pct(0.0), 100)

    def test_soil_calibration_rejects_equal_endpoints(self):
        with self.assertRaises(ValueError):
            soil_moisture_pct(0.5, dry_value=0.5, wet_value=0.5)


if __name__ == "__main__":
    unittest.main()
