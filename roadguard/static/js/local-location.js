(() => {
  const locateButton = document.getElementById("locate-laptop");
  if (!locateButton) return;

  const locationStatus = document.getElementById("laptop-location-status");
  const coordinatesLabel = document.getElementById("laptop-location-coordinates");
  const accuracyLabel = document.getElementById("laptop-location-accuracy");
  const timeLabel = document.getElementById("laptop-location-time");
  const emptyState = document.getElementById("vehicle-position-empty");
  const mapMarker = document.getElementById("laptop-map-marker");
  const mapCoordinateLabel = document.getElementById("laptop-map-coordinate");

  const showEmptyState = () => {
    if (mapMarker) mapMarker.hidden = true;
    if (emptyState) emptyState.hidden = false;
  };

  const onPosition = (position) => {
    const coords = position && position.coords;
    const latitude = coords && coords.latitude;
    const longitude = coords && coords.longitude;
    const accuracy = coords && coords.accuracy;
    const timestamp = position && position.timestamp;
    const age = Date.now() - timestamp;
    const validPosition = typeof latitude === "number" && Number.isFinite(latitude)
      && latitude >= -90 && latitude <= 90
      && typeof longitude === "number" && Number.isFinite(longitude)
      && longitude >= -180 && longitude <= 180
      && typeof accuracy === "number" && Number.isFinite(accuracy) && accuracy >= 0
      && typeof timestamp === "number" && Number.isFinite(timestamp)
      && age >= -10000 && age <= 120000;

    if (!validPosition) {
      coordinatesLabel.textContent = "UNAVAILABLE";
      locationStatus.textContent = "The browser returned invalid or stale location data. Please try again.";
      showEmptyState();
      locateButton.disabled = false;
      return;
    }

    const formattedCoordinates = `${latitude.toFixed(5)}, ${longitude.toFixed(5)}`;
    coordinatesLabel.textContent = formattedCoordinates;
    accuracyLabel.textContent = `±${Math.round(accuracy)} m`;
    timeLabel.textContent = new Date(timestamp).toLocaleString();
    if (mapCoordinateLabel) mapCoordinateLabel.textContent = formattedCoordinates;
    if (mapMarker) mapMarker.hidden = false;
    if (emptyState) emptyState.hidden = true;
    locationStatus.textContent = "Laptop location shown in this page only. It has not been sent to the NEXUS server or a map provider.";
    locateButton.disabled = false;
  };

  const onPositionError = (error) => {
    coordinatesLabel.textContent = "UNAVAILABLE";
    accuracyLabel.textContent = "UNKNOWN";
    timeLabel.textContent = "—";
    const message = error.code === 1
      ? "Location permission denied. Allow location for this site in your browser settings, then try again."
      : error.code === 3
        ? "Location request timed out. Please try again."
        : "The browser could not determine this laptop's location.";
    locationStatus.textContent = message;
    showEmptyState();
    locateButton.disabled = false;
  };

  locateButton.addEventListener("click", () => {
    showEmptyState();
    coordinatesLabel.textContent = "REQUESTING";
    accuracyLabel.textContent = "UNKNOWN";
    timeLabel.textContent = "—";
    if (!navigator.geolocation || typeof navigator.geolocation.getCurrentPosition !== "function") {
      coordinatesLabel.textContent = "UNAVAILABLE";
      locationStatus.textContent = "Location is unavailable in this browser.";
      return;
    }

    locateButton.disabled = true;
    locationStatus.textContent = "Waiting for browser location permission and a current position…";
    try {
      navigator.geolocation.getCurrentPosition(
        onPosition,
        onPositionError,
        {enableHighAccuracy: false, maximumAge: 0, timeout: 15000}
      );
    } catch (error) {
      locateButton.disabled = false;
      coordinatesLabel.textContent = "UNAVAILABLE";
      locationStatus.textContent = `Location request failed: ${error.message}`;
    }
  });
})();
