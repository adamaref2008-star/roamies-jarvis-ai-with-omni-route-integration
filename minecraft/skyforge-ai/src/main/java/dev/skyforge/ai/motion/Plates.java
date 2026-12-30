package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.client.SuitModel;
import dev.skyforge.mixin.ModelPartAccessor;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.util.Mth;

/** Draws a suit piece as loose plates on their way in, instead of one solid part. */
public final class Plates {
   private Plates() {
   }

   /** Where a plate is on its way: 0 far out, 1 in place. {@code order} runs from 0 to 1 over the piece. */
   public interface Way {
      float at(float order);
   }

   /** Told about each plate as it is drawn: its order, how far in it is, and the pose at its middle. */
   public interface Seen {
      void plate(float order, float in, PoseStack pose, float x, float y, float z);
   }

   private static int count(ModelPart part) {
      if (!part.visible) {
         return 0;
      }
      ModelPartAccessor a = (ModelPartAccessor)(Object)part;
      int n = part.skipDraw ? 0 : a.skyforge$cubes().size();
      for (ModelPart c : a.skyforge$children().values()) {
         n += count(c);
      }
      return n;
   }

   public static List<ModelPart> parts(SuitModel m) {
      return List.of(m.rightLeg, m.leftLeg, m.body, m.rightArm, m.leftArm, m.head);
   }

   public static void draw(SuitModel m, PoseStack pose, VertexConsumer vc, int light, int argb, float reach, Way way, Seen seen) {
      List<ModelPart> all = new ArrayList<>(parts(m));
      int total = 0;
      for (ModelPart p : all) {
         total += count(p);
      }
      int[] n = {0, Math.max(1, total)};
      for (ModelPart p : all) {
         part(p, pose, vc, light, argb, reach, way, seen, n);
      }
   }

   private static void part(ModelPart part, PoseStack pose, VertexConsumer vc, int light, int argb, float reach, Way way, Seen seen, int[] n) {
      if (!part.visible) {
         return;
      }
      ModelPartAccessor a = (ModelPartAccessor)(Object)part;
      pose.pushPose();
      part.translateAndRotate(pose);
      if (!part.skipDraw) {
         for (ModelPart.Cube c : a.skyforge$cubes()) {
            float order = n[0]++ / (float)n[1], in = Mth.clamp(way.at(order), 0, 1);
            if (in <= 0) {
               continue;
            }
            float x = (c.minX + c.maxX) / 32, y = (c.minY + c.maxY) / 32, z = (c.minZ + c.maxZ) / 32, k = 1 - in;
            k = k * k * k;
            pose.pushPose();
            if (k > 0.001F) {
               // straight out from the body, with a turn that is gone by the time it lands
               float l = Math.max(0.05F, (float)Math.hypot(x, z)), ox = Math.abs(x) < 0.03F && Math.abs(z) < 0.03F ? 0 : x / l, oz = ox == 0 && Math.abs(z) < 0.03F ? -1 : z / l;
               float spin = (n[0] % 2 == 0 ? 1 : -1) * k;
               pose.translate(ox * reach * k, (n[0] % 3 - 1) * reach * 0.25F * k, oz * reach * k);
               pose.translate(x, y, z);
               pose.mulPose(new org.joml.Quaternionf().rotationXYZ(spin * 2.2F, spin * 3.1F, spin * 1.2F));
               pose.translate(-x, -y, -z);
            }
            c.compile(pose.last(), vc, light, OverlayTexture.NO_OVERLAY, argb);
            if (seen != null) {
               seen.plate(order, in, pose, x, y, z);
            }
            pose.popPose();
         }
      }
      for (ModelPart c : a.skyforge$children().values()) {
         part(c, pose, vc, light, argb, reach, way, seen, n);
      }
      pose.popPose();
   }
}
