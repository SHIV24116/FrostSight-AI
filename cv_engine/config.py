"""FrostSight CV defaults. See contracts/README.md before changing shared values."""

# Capture
FRAME_SIZE = (640, 360)  # OpenCV takes (width, height). Both views must align.
FRAME_STRIDE = 3  # Process frames 0, 3, 6, ... to reduce work per second.

# Feature extraction

FEATURE_NAMES = (
    "contrast",
    "sharpness",
    "saturation",
    "edge_density",
    "dark_channel",
)

# Existing five-feature bundles stay usable until a new model is validated.
EXTENDED_FEATURE_NAMES = FEATURE_NAMES + ("luminance", "shadow_fraction", "highlight_fraction",
                                          "road_contrast", "road_edge_density")

# For canny edge detection method
CANNY_LOW = 50  # Keep weak edges above this threshold if linked to strong ones.
CANNY_HIGH = 150  # Gradients above this threshold establish strong edges.
DARK_CHANNEL_SIZE = 15  # Side length in pixels of the local minimum window.

# Adaptive enhancement
# Each entry pairs the automatic method with the warning shown to the operator.
# "none" preserves the original pixels. None means there is no warning.
AUTO_POLICY = {
    "clear": ("none", None),
    "light": ("clahe", None),
    "moderate": ("dcp", None),
    "dense": ("dcp_conservative", "limited_visibility"),
    "unknown": ("none", "insufficient_visibility"),
}

# CLAHE adjusts contrast locally on the luminance channel.
CLAHE_CLIP_LIMIT = 2.0  # Limit local contrast amplification to control noise.
CLAHE_TILE_GRID = (8, 8)  # Number of regions across and down, in tiles.

# Dark Channel Prior (DCP). These strengths are provisional tuning choices.
#  I(x)=J(x)t(x)+A(1-t(x))
#  t(x) = 1 - omega * dark_channel(I / A), lower omega retains more haze.
#  J(x)=[(I(x)-A)/max(t(x),to)]+A
DCP_OMEGA = 0.90  # Standard strength for moderate fog.
DCP_CONSERVATIVE_OMEGA = 0.75  # Reduce amplification when detail is scarce.
DCP_MIN_TRANSMISSION = 0.10  # Floor the reconstruction divisor to limit noise.

# Random Forest training
FOREST_TREES = 150  # Number of trees whose predictions the classifier combines.
RANDOM_SEED = 42  # Make repeated training runs comparable on the same data.
