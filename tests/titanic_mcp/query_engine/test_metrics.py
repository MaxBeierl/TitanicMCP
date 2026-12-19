def test_every_metric_of_the_model_is_mapped_to_sql(metric_mapper, render, metric):
    assert render(metric_mapper.map(metric))
