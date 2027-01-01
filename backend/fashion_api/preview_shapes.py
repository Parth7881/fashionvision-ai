from base64 import b64encode

MAX = "tryon-max"
V16 = "tryon-v1.6"
GOOGLE = "virtual-try-on-001"


def request_shapes(person, product):
    """Offline serialization only. No provider calls or credential handling."""
    p = b64encode(person).decode("ascii")
    g = b64encode(product).decode("ascii")
    prefix = "data:image/png;base64,"
    shared = {
        "model_image": prefix + p,
        "return_base64": True,
        "output_format": "png",
    }
    return {
        MAX: {
            "model_name": MAX,
            "inputs": {
                **shared,
                "product_image": prefix + g,
                "resolution": "1k",
                "generation_mode": "balanced",
                "num_images": 1,
            },
        },
        V16: {
            "model_name": V16,
            "inputs": {
                **shared,
                "garment_image": prefix + g,
                "category": "tops",
                "mode": "balanced",
                "moderation_level": "conservative",
                "garment_photo_type": "flat-lay",
                "num_samples": 1,
            },
        },
        GOOGLE: {
            "instances": [
                {
                    "personImage": {"image": {"bytesBase64Encoded": p}},
                    "productImages": [{"image": {"bytesBase64Encoded": g}}],
                }
            ],
            "parameters": {"sampleCount": 1},
        },
    }
