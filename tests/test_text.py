from travel_risk.text.zero_shot import (_blocks, _mask_names, _split_long,
                                       clause_names_no_risk, heading_label)


def test_blocks_track_headings_and_skip_containers():
    html = ("<h3>Crime</h3><p>Petty crime occurs.</p>"
            "<h4>Violent crime</h4><ul><li><p>Armed robbery happens.</p></li></ul>"
            "<h3>Road safety</h3><p>Roads are poor.</p>")
    out = _blocks(html)
    assert [t for _, t in out] == ["Petty crime occurs.", "Armed robbery happens.",
                                   "Roads are poor."]
    assert out[1][0] == {"h3": "Crime", "h4": "Violent crime"}
    assert out[2][0] == {"h3": "Road safety"}          # a new h3 drops the old h4


def test_blocks_plain_text():
    assert _blocks("Exercise normal precautions.") == [({}, "Exercise normal precautions.")]


def test_split_long_keeps_sentences_whole():
    text = " ".join(["One two three four five."] * 10)   # 50 words
    parts = _split_long(text, max_words=12)
    assert all(len(p.split()) <= 12 for p in parts)
    assert " ".join(parts) == text


def test_mask_names_makes_templates_equal():
    a = _mask_names("Terrorists are very likely to try to carry out attacks in Mali.", ["Mali"])
    b = _mask_names("Terrorists are very likely to try to carry out attacks in Chad.", ["Chad"])
    assert a == b


def test_heading_labels():
    assert heading_label("Terrorist kidnap") == "kidnapping"     # kidnap beats terrorism
    assert heading_label("Road travel") == "road safety"
    assert heading_label("Roadblocks") is None                   # checkpoints, not traffic
    assert heading_label("Swimming safety") == "water safety"
    assert heading_label("Petty crime") == "crime"
    assert heading_label("Earthquakes and tsunamis") == "natural hazard"
    assert heading_label("Taxis") is None                        # mixed risk, left out


def test_clause_names_no_risk():
    assert clause_names_no_risk("Exercise normal precaution in Singapore .")
    assert not clause_names_no_risk("Exercise normal precautions in Spain due to terrorism.")
    assert not clause_names_no_risk("Exercise increased caution Crime")
    assert not clause_names_no_risk("Reconsider travel to Haiti due to kidnapping.")
