#!/usr/bin/env python3
import json
import os
import sys

import cv2


def detect_faces(gray, detector, angles, mirrored=False):
    height, width = gray.shape[:2]
    search_image = cv2.flip(gray, 1) if mirrored else gray
    detections = []

    for angle in angles:
        if angle:
            rotation = cv2.getRotationMatrix2D(((width - 1) / 2.0, (height - 1) / 2.0), angle, 1.0)
            image = cv2.warpAffine(search_image, rotation, (width, height))
            inverse_rotation = cv2.invertAffineTransform(rotation)
        else:
            image = search_image
            inverse_rotation = None

        faces = detector.detectMultiScale(
            image,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(40, 40),
        )
        for x, y, face_width, face_height in faces:
            center_x = float(x + face_width / 2.0)
            center_y = float(y + face_height / 2.0)
            if inverse_rotation is not None:
                center_x, center_y = (
                    float(inverse_rotation[0, 0] * center_x + inverse_rotation[0, 1] * center_y + inverse_rotation[0, 2]),
                    float(inverse_rotation[1, 0] * center_x + inverse_rotation[1, 1] * center_y + inverse_rotation[1, 2]),
                )
            if mirrored:
                center_x = width - center_x
            if 0 <= center_x < width and 0 <= center_y < height:
                detections.append((face_width * face_height, center_x, center_y, face_width, face_height))

    return detections


def load_detectors():
    cascade_dir = cv2.data.haarcascades
    frontal_detector = cv2.CascadeClassifier(cascade_dir + "haarcascade_frontalface_default.xml")
    profile_detector = cv2.CascadeClassifier(cascade_dir + "haarcascade_profileface.xml")
    if frontal_detector.empty() or profile_detector.empty():
        raise RuntimeError("Could not load the face detection classifiers.")
    return frontal_detector, profile_detector


def find_faces(image, frontal_detector, profile_detector):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    faces = detect_faces(gray, frontal_detector, (-15, 0, 15))
    faces.extend(detect_faces(gray, profile_detector, (0,)))
    faces.extend(detect_faces(gray, profile_detector, (0,), mirrored=True))
    return faces


def find_tracking_faces(image, frontal_detector, profile_detector):
    height, width = image.shape[:2]
    scale = min(1.0, 1280.0 / max(height, width))
    if scale < 1.0:
        resized = cv2.resize(
            image,
            (max(1, int(round(width * scale))), max(1, int(round(height * scale)))),
            interpolation=cv2.INTER_AREA,
        )
    else:
        resized = image

    resized_height, resized_width = resized.shape[:2]
    scale_x = width / float(resized_width)
    scale_y = height / float(resized_height)
    gray = cv2.equalizeHist(cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY))
    min_size = max(16, int(round(40 / max(scale_x, scale_y))))
    faces = frontal_detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(min_size, min_size))
    mirrored = False
    if len(faces) == 0:
        faces = profile_detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(min_size, min_size))
        if len(faces) == 0:
            faces = profile_detector.detectMultiScale(cv2.flip(gray, 1), scaleFactor=1.1, minNeighbors=5, minSize=(min_size, min_size))
            mirrored = True

    detections = []
    for x, y, face_width, face_height in faces:
        center_x = (x + face_width / 2.0) * scale_x
        center_y = (y + face_height / 2.0) * scale_y
        if mirrored:
            center_x = width - center_x
        detections.append((face_width * face_height * scale_x * scale_y, center_x, center_y, face_width * scale_x, face_height * scale_y))
    return detections


def smooth_track(tracked):
    if len(tracked) < 2:
        return
    original_centers = [(result["centerX"], result["centerY"]) for result in tracked]
    for index, result in enumerate(tracked):
        first_edge = max(1, index - 2)
        last_edge = min(len(tracked) - 1, index + 2)
        peak_speed = max(
            ((original_centers[edge][0] - original_centers[edge - 1][0]) ** 2 +
             (original_centers[edge][1] - original_centers[edge - 1][1]) ** 2) ** 0.5
            for edge in range(first_edge, last_edge + 1)
        )
        face_width = float(result.get("faceWidth", 0) or 0)
        noise_threshold = max(3.0, min(12.0, face_width * 0.04))
        if peak_speed > noise_threshold * 2:
            radius = 1
        elif peak_speed > noise_threshold:
            radius = 3
        else:
            radius = 5

        weighted_x = 0.0
        weighted_y = 0.0
        weight_total = 0
        for offset in range(-radius, radius + 1):
            sample_index = min(max(index + offset, 0), len(tracked) - 1)
            sample_x, sample_y = original_centers[sample_index]
            weight = radius + 1 - abs(offset)
            weighted_x += sample_x * weight
            weighted_y += sample_y * weight
            weight_total += weight
        result["centerX"] = weighted_x / weight_total
        result["centerY"] = weighted_y / weight_total


def track_frames(frame_dir, expected_frame_count=None):
    try:
        frontal_detector, profile_detector = load_detectors()
    except RuntimeError as error:
        return {"error": str(error)}

    filenames = sorted(name for name in os.listdir(frame_dir) if name.lower().endswith(".png"))
    if not filenames:
        return {"error": "No tracking frames were exported."}

    frame_indices = []
    for filename in filenames:
        try:
            frame_indices.append(int(os.path.splitext(filename)[0]))
        except ValueError:
            return {"error": "Invalid tracking frame filename " + filename + "."}
    frame_count = expected_frame_count if expected_frame_count is not None else max(frame_indices) + 1
    if frame_count < 1 or any(index < 0 or index >= frame_count for index in frame_indices):
        return {"error": "Tracking frame indices are outside the selected range."}

    tracked = [None] * frame_count
    previous_center = None
    for processed_count, (filename, frame_index) in enumerate(zip(filenames, frame_indices), start=1):
        image = cv2.imread(os.path.join(frame_dir, filename))
        if image is None:
            return {"error": "Could not read tracking frame " + filename + "."}
        height, width = image.shape[:2]
        faces = find_tracking_faces(image, frontal_detector, profile_detector)
        if not faces:
            tracked[frame_index] = None
        else:
            if previous_center is None:
                selected = max(faces, key=lambda face: face[0])
            else:
                selected = min(faces, key=lambda face: (
                    (face[1] - previous_center[0]) ** 2 + (face[2] - previous_center[1]) ** 2,
                    -face[0],
                ))
            previous_center = (selected[1], selected[2])
            tracked[frame_index] = {
                "centerX": selected[1],
                "centerY": selected[2],
                "width": width,
                "height": height,
                "faceWidth": selected[3],
                "faceHeight": selected[4],
            }
        print("TK_PROGRESS\t" + str(processed_count) + "\t" + str(len(filenames)), file=sys.stderr, flush=True)

    valid_indices = [index for index, result in enumerate(tracked) if result is not None]
    if not valid_indices:
        return {"error": "No face found in the selected layer frames."}

    for index, result in enumerate(tracked):
        if result is not None:
            continue
        previous = max((valid for valid in valid_indices if valid < index), default=None)
        following = min((valid for valid in valid_indices if valid > index), default=None)
        if previous is None:
            tracked[index] = dict(tracked[following])
        elif following is None:
            tracked[index] = dict(tracked[previous])
        else:
            ratio = (index - previous) / (following - previous)
            before = tracked[previous]
            after = tracked[following]
            tracked[index] = {
                "centerX": before["centerX"] + (after["centerX"] - before["centerX"]) * ratio,
                "centerY": before["centerY"] + (after["centerY"] - before["centerY"]) * ratio,
                "width": before["width"],
                "height": before["height"],
                "faceWidth": before.get("faceWidth", after.get("faceWidth", 0)),
                "faceHeight": before.get("faceHeight", after.get("faceHeight", 0)),
            }
    smooth_track(tracked)
    return tracked


def main():
    if len(sys.argv) in (3, 4) and sys.argv[1] == "--track":
        try:
            frame_count = int(sys.argv[3]) if len(sys.argv) == 4 else None
        except ValueError:
            print(json.dumps({"error": "Invalid expected tracking frame count."}))
            return 1
        print(json.dumps(track_frames(sys.argv[2], frame_count)))
        return 0
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No image path provided."}))
        return 1

    image_path = sys.argv[1]
    image = cv2.imread(image_path)
    if image is None:
        print(json.dumps({"error": "Could not read the frame image."}))
        return 1

    height, width = image.shape[:2]
    try:
        frontal_detector, profile_detector = load_detectors()
    except RuntimeError as error:
        print(json.dumps({"error": str(error)}))
        return 1
    faces = find_faces(image, frontal_detector, profile_detector)

    if len(faces) == 0:
        print(json.dumps({"error": "No face found in the selected layer frame.", "width": width, "height": height}))
        return 0

    _, center_x, center_y, face_width, face_height = max(faces, key=lambda face: face[0])
    print(json.dumps({
        "centerX": float(center_x),
        "centerY": float(center_y),
        "width": int(width),
        "height": int(height),
        "faceWidth": int(face_width),
        "faceHeight": int(face_height),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
