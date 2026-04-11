def calculate_mass_kg(volume_cm3, density_g_cm3):
    mass = (float(volume_cm3) * float(density_g_cm3)) / 1000.0          #Calculating mass in kg from volume in cm^3 and density in g/cm^3
    return mass