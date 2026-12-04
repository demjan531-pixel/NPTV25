from io import BytesIO

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError


MAX_UPLOAD_SIZE = 4 * 1024 * 1024
IMAGE_FORMATS = ("JPEG", "PNG", "WEBP", "GIF")


def prepare_profile_image(upload, *, can_use_gif, size):
    if upload.size > MAX_UPLOAD_SIZE:
        raise ValidationError("Размер файла должен быть до 4 МБ.")

    result = BytesIO()
    try:
        # Identify and decode the image on the server. Store only pixels we re-encoded.
        with Image.open(upload, formats=IMAGE_FORMATS) as source:
            if source.width * source.height > 12_000_000:
                raise ValidationError("Слишком большое разрешение изображения.")
            if source.format == "GIF":
                if not can_use_gif:
                    raise ValidationError("GIF могут загружать только администраторы.")
                save_gif(source, result, size)
                content_type = "image/gif"
            else:
                if getattr(source, "is_animated", False):
                    raise ValidationError("Для анимации используй GIF.")
                frame = ImageOps.exif_transpose(source).convert("RGBA")
                frame.thumbnail(size, Image.Resampling.LANCZOS)
                frame.save(result, "WEBP", quality=86)
                content_type = "image/webp"
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as error:
        raise ValidationError("Не удалось открыть изображение. Выбери JPEG, PNG, WebP или GIF.") from error

    if result.tell() > MAX_UPLOAD_SIZE:
        raise ValidationError("Обработанное изображение превышает 4 МБ.")
    return content_type, result.getvalue()


def save_gif(source, output, size):
    frames, durations = [], []
    for frame in ImageSequence.Iterator(source):
        if len(frames) >= 100 or (len(frames) + 1) * source.width * source.height > 36_000_000:
            raise ValidationError("Слишком длинная анимация или слишком крупные кадры.")
        durations.append(max(20, frame.info.get("duration", 100)))
        image = frame.convert("RGBA")
        image.thumbnail(size, Image.Resampling.LANCZOS)
        frames.append(image)
    frames[0].save(
        output, "GIF", save_all=True, append_images=frames[1:],
        duration=durations, loop=source.info.get("loop", 0), disposal=2,
    )
