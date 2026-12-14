from app.services.geo import haversine_km

TUNIS = (36.8065, 10.1815)
SFAX = (34.7406, 10.7603)

def test_same_point_is_zero():
    assert haversine_km(*TUNIS, *TUNIS) == 0

def test_tunis_sfax_about_235_km():
    assert 225 <= haversine_km(*TUNIS, *SFAX) <= 245

def test_symmetric():
    assert haversine_km(*TUNIS, *SFAX) == haversine_km(*SFAX, *TUNIS)