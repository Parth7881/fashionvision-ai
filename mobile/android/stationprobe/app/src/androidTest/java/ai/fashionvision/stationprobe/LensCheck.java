package ai.fashionvision.stationprobe;

import android.Manifest;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.Rect;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureResult;
import android.os.Build;
import android.os.Bundle;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Standalone debug instrumentation. Reads characteristic availability only. */
public final class LensCheck extends Instrumentation {
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        start();
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            Context context = getTargetContext();
            CameraManager manager = context.getSystemService(CameraManager.class);
            boolean granted = context.checkSelfPermission(Manifest.permission.CAMERA)
                    == PackageManager.PERMISSION_GRANTED;
            LensCounts publicRear = new LensCounts();
            LensCounts members = new LensCounts();
            Set<String> childIds = new HashSet<>();
            int rear = 0;
            int frameMode = 0;
            int frameCrop = 0;
            int frameLens = 0;
            int sameArea = 0;
            for (String id : manager.getCameraIdList()) {
                CameraCharacteristics c = manager.getCameraCharacteristics(id);
                Integer facing = c.get(CameraCharacteristics.LENS_FACING);
                if (facing == null || facing != CameraCharacteristics.LENS_FACING_BACK) continue;
                rear++;
                inspect(c, granted, publicRear);
                if (Build.VERSION.SDK_INT >= 28) {
                    childIds.addAll(c.getPhysicalCameraIds());
                    Rect active = c.get(CameraCharacteristics.SENSOR_INFO_ACTIVE_ARRAY_SIZE);
                    Rect before = c.get(CameraCharacteristics.SENSOR_INFO_PRE_CORRECTION_ACTIVE_ARRAY_SIZE);
                    if (active != null && active.equals(before)) sameArea++;
                    List<CaptureResult.Key<?>> keys = c.getAvailableCaptureResultKeys();
                    if (keys != null) {
                        if (keys.contains(CaptureResult.DISTORTION_CORRECTION_MODE)) frameMode++;
                        if (keys.contains(CaptureResult.SCALER_CROP_REGION)) frameCrop++;
                        if (keys.contains(CaptureResult.LENS_INTRINSIC_CALIBRATION)
                                && keys.contains(CaptureResult.LENS_DISTORTION)) frameLens++;
                    }
                }
            }
            // Logical-camera members are a separate population, possibly overlapping
            // public IDs. Never infer that they are selectable as independent streams.
            int unavailable = 0;
            for (String id : childIds) {
                try {
                    inspect(manager.getCameraCharacteristics(id), granted, members);
                } catch (CameraAccessException | RuntimeException missing) {
                    unavailable++;
                }
            }
            result.putInt("members", childIds.size());
            result.putInt("advertises_frame_mode", frameMode);
            result.putInt("advertises_frame_crop", frameCrop);
            result.putInt("advertises_frame_lens_pair", frameLens);
            result.putInt("same_sensor_rectangles", sameArea);
            result.putInt("members_unavailable", unavailable);
            result.putBoolean("camera_permission", granted);
            result.putInt("rear", rear);
            report(result, "", publicRear);
            report(result, "member_", members);
            result.putString("status", rear == 0 ? "no_rear" : "metadata_only");
            finish(Activity.RESULT_OK, result);
        } catch (CameraAccessException | RuntimeException unavailable) {
            Bundle error = new Bundle();
            error.putString("status", "metadata_unavailable");
            finish(Activity.RESULT_CANCELED, error);
        }
    }

    private static void report(Bundle result, String prefix, LensCounts counts) {
        for (LensEvidence state : LensEvidence.values()) {
            result.putInt(prefix + state.name(), counts.total(state));
        }
        result.putInt(prefix + "no_intrinsics", counts.noIntrinsics);
        result.putInt(prefix + "no_distortion", counts.noDistortion);
        result.putInt(prefix + "no_area", counts.noArea);
        result.putInt(prefix + "no_modes", counts.noModes);
        result.putInt(prefix + "depth_output", counts.depthOutput);
        result.putInt(prefix + "numeric_pair", counts.numericPair);
        result.putInt(prefix + "nonzero_distortion", counts.nonzeroDistortion);
        result.putInt(prefix + "nonzero_skew", counts.nonzeroSkew);
    }

    private static void inspect(CameraCharacteristics c, boolean granted, LensCounts counts) {
        if (Build.VERSION.SDK_INT < 28) {
            counts.legacy++;
            return;
        }
        int[] capabilities = c.get(CameraCharacteristics.REQUEST_AVAILABLE_CAPABILITIES);
        Rect area = c.get(CameraCharacteristics.SENSOR_INFO_PRE_CORRECTION_ACTIVE_ARRAY_SIZE);
        int[] modes = c.get(CameraCharacteristics.DISTORTION_CORRECTION_AVAILABLE_MODES);
        counts.add(
                c.get(CameraCharacteristics.LENS_INTRINSIC_CALIBRATION),
                c.get(CameraCharacteristics.LENS_DISTORTION),
                area == null ? 0 : area.width(), area == null ? 0 : area.height(),
                modes != null && modes.length > 0, granted);
        if (capabilities != null) {
            for (int value : capabilities) {
                if (value == CameraCharacteristics.REQUEST_AVAILABLE_CAPABILITIES_DEPTH_OUTPUT) {
                    counts.depthOutput++;
                    break;
                }
            }
        }
    }
}
