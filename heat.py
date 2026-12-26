import ee
import folium

ee.Initialize(project='heat-island-detector')

# Circle of 12 km around Nashik center
nashik = ee.Geometry.Point([73.7898, 19.9975])
area = nashik.buffer(12000)

# Landsat 8 and 9, last summer, low cloud
def prep(img):
    st = img.select('ST_B10').multiply(0.00341802).add(149.0).subtract(273.15)
    return st.rename('temp').copyProperties(img, ['system:time_start'])

col = (ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')
       .merge(ee.ImageCollection('LANDSAT/LC09/C02/T1_L2'))
       .filterBounds(area)
       .filterDate('2026-03-01', '2026-05-31')
       .filter(ee.Filter.lt('CLOUD_COVER', 20))
       .map(prep))

heat = col.median().clip(area)

m = folium.Map(location=[19.9975, 73.7898], zoom_start=12, tiles=None)
folium.TileLayer(
    tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
    attr='Esri', name='Streets').add_to(m)
url = heat.getMapId({'min': 25, 'max': 50,
                     'palette': ['blue', 'yellow', 'red']})['tile_fetcher'].url_format
folium.TileLayer(tiles=url, attr='Google Earth Engine',
                 name='Surface temp', overlay=True).add_to(m)
folium.LayerControl().add_to(m)
m.save('nashik_heat.html')
print('Done, open nashik_heat.html')