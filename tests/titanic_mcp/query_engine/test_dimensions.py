def test_every_dimension_of_the_model_is_mapped_to_its_column(dimension_mapper, render, dimension):
    assert render(dimension_mapper.map(dimension)) == f"passengers.{dimension}"
