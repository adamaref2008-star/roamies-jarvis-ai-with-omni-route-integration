package dev.skyforge.ai.motion;

import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.Model;
import net.minecraft.client.model.geom.ModelPart;

/**
 * A suit is drawn in several goes: its plates as armour, then its lights, flames and machinery. Other animation mods may move the body or the
 * armour in between, and then the lights hang in the air beside the hands. So the body is measured once, and every go is put back to that.
 */
public final class Still {
   private static final float[] KEPT = new float[36];
   private static Object body;

   private Still() {
   }

   private static ModelPart[] parts(HumanoidModel<?> m) {
      return new ModelPart[]{m.head, m.body, m.rightArm, m.leftArm, m.rightLeg, m.leftLeg};
   }

   /** The body as it stands now is what the whole suit follows. Null: nobody in a suit. */
   public static void measure(HumanoidModel<?> m) {
      body = m;
      if (m == null) {
         return;
      }
      int i = 0;
      for (ModelPart p : parts(m)) {
         KEPT[i++] = p.x;
         KEPT[i++] = p.y;
         KEPT[i++] = p.z;
         KEPT[i++] = p.xRot;
         KEPT[i++] = p.yRot;
         KEPT[i++] = p.zRot;
      }
   }

   /** Puts {@code m}, the wearer's body or a suit on it, back to how it was measured. */
   public static void hold(Object wearer, Model m) {
      if (body == null || wearer != body || !(m instanceof HumanoidModel<?> h)) {
         return;
      }
      int i = 0;
      for (ModelPart p : parts(h)) {
         p.x = KEPT[i++];
         p.y = KEPT[i++];
         p.z = KEPT[i++];
         p.xRot = KEPT[i++];
         p.yRot = KEPT[i++];
         p.zRot = KEPT[i++];
      }
   }
}
