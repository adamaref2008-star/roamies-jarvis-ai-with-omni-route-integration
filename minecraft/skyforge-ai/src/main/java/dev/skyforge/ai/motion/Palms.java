package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.suit.Suit;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import org.joml.Vector3f;

/** Where a suit's hands really end. Gloves differ a lot in size, so each is measured once, on the very shape that is drawn. */
public final class Palms {
   private static final Map<SuitModel, Vector3f[]> ENDS = new IdentityHashMap<>();

   private Palms() {
   }

   /** The middle of the hand's end face, in the arm's own pixels. */
   public static Vector3f end(Suit suit, LivingEntity wearer, boolean left) {
      if (suit == null) {
         return new Vector3f(left ? 1 : -1, 10, 0);
      }
      SuitModel m = SuitRender.model(suit, EquipmentSlot.CHEST, wearer);
      if (ENDS.size() > 200) {                          // designs come and go
         ENDS.clear();
      }
      return ENDS.computeIfAbsent(m, k -> new Vector3f[]{measure(k.rightArm, -1), measure(k.leftArm, 1)})[left ? 1 : 0];
   }

   private static Vector3f measure(ModelPart arm, float middle) {
      List<Vector3f> all = new ArrayList<>();
      PartPose was = arm.storePose();
      boolean shown = arm.visible;
      try {
         arm.loadPose(PartPose.ZERO);
         arm.visible = true;
         arm.render(new PoseStack(), new Corners(all), 0, 0);
      } finally {
         arm.loadPose(was);
         arm.visible = shown;
      }
      // the lowest face that lies under the middle of the arm: blades and fins beside the hand don't count
      float low = 10;
      for (int i = 0; i + 3 < all.size(); i += 4) {
         float x0 = 99, x1 = -99, z0 = 99, z1 = -99, y = -99;
         for (int k = i; k < i + 4; k++) {
            Vector3f v = all.get(k);
            x0 = Math.min(x0, v.x);
            x1 = Math.max(x1, v.x);
            z0 = Math.min(z0, v.z);
            z1 = Math.max(z1, v.z);
            y = Math.max(y, v.y);
         }
         if (x0 <= middle && x1 >= middle && z0 <= 0 && z1 >= 0) {
            low = Math.max(low, y);
         }
      }
      return new Vector3f(middle, Mth.clamp(low, 10, 17), 0);
   }

   private record Corners(List<Vector3f> all) implements VertexConsumer {
      @Override
      public VertexConsumer addVertex(float x, float y, float z) {
         all.add(new Vector3f(x, y, z).mul(16));
         return this;
      }

      @Override
      public VertexConsumer setColor(int r, int g, int b, int a) {
         return this;
      }

      @Override
      public VertexConsumer setUv(float u, float v) {
         return this;
      }

      @Override
      public VertexConsumer setUv1(int u, int v) {
         return this;
      }

      @Override
      public VertexConsumer setUv2(int u, int v) {
         return this;
      }

      @Override
      public VertexConsumer setNormal(float x, float y, float z) {
         return this;
      }
   }
}
