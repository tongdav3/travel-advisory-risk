from travel_risk.features.build import classify_cause, uk_level


def test_uk_level_mapping():
    assert uk_level(float("nan")) == (0, False)
    assert uk_level("") == (0, False)
    assert uk_level("avoid_all_travel_to_parts") == (1, True)
    assert uk_level("avoid_all_but_essential_travel_to_parts") == (1, True)
    assert uk_level("avoid_all_but_essential_travel_to_whole_country") == (2, False)
    assert uk_level("avoid_all_travel_to_whole_country") == (3, False)
    # whole-country status wins over parts
    assert uk_level("avoid_all_but_essential_travel_to_whole_country;"
                    "avoid_all_travel_to_parts") == (2, True)


def test_cause_classes():
    cases = {
        "Veh. Accid-Auto": "road", "Vehicle Accident - Motorcycle": "road",
        "Veh. Accid-Pedestr.": "road", "Veh. Accid-Train": "other_transport",
        "Air Accident": "other_transport", "Homocide": "homicide",
        "homicide": "homicide", "Terrorist Action": "terrorism_conflict",
        "Execution": "terrorism_conflict", "Drowning-OCEAN": "drowning",
        "Drowning - Pool¬?": "drowning", "Other Accident - Fall": "other_accident",
        "Undetermined/Unknown": "unknown", "Other": "unknown", "Natural Disaster": "disaster",
        "Drug-Related": "drug_related", "Suicide": "suicide",
    }
    for raw, want in cases.items():
        assert classify_cause(raw) == want, raw
