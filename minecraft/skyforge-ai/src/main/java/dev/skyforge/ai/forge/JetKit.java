package dev.skyforge.ai.forge;

import dev.skyforge.client.Fx;
import dev.skyforge.client.HardSurface;
import dev.skyforge.client.SuitModel;
import dev.skyforge.mixin.ModelPartAccessor;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.player.AbstractClientPlayer;
import net.minecraft.client.resources.PlayerSkin;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ArmorItem;
import net.minecraft.world.item.ItemStack;

/**
 * The jet gloves and jet boots as they are worn: a cuff, a turbine on the outside that spins with the throttle, flaps that open
 * in flight, and a nozzle. They fit whoever wears them: thin arms, thick sleeves, and ordinary armour underneath.
 */
public final class JetKit {
   private static final List<Shape.Plate> PLATES = new ArrayList<>();

   private JetKit() {
   }

   private static void add(String on, double x, double y, double z, double w, double h, double d, char paint, double tilt) {
      PLATES.add(new Shape.Plate(on, (float)x, (float)y, (float)z, (float)w, (float)h, (float)d, paint, (float)tilt, 0, 0, false));
   }

   static {
      // the glove: x -2 is the outside, 2 the body side; y 12 would be the finger tips
      add("arms", -2.4, 5.6, -2.4, 4.8, 4.6, 4.8, 'd', 0);
      add("arms", -2.75, 4.7, -2.75, 5.5, 1.2, 5.5, 's', 0);
      add("arms", -2.6, 5.9, -2.6, 5.2, 0.45, 5.2, 'a', 0);
      add("arms", -2.65, 9.1, -2.65, 5.3, 1, 5.3, 's', 0);
      add("arms", -2.5, 8.55, -2.5, 5, 0.5, 5, 'a', 0);
      add("arms", -2.3, 9.4, -2.3, 4.6, 2.1, 4.6, 'd', 0);
      add("arms", -1.6, 11.4, -1.5, 3, 0.5, 3, 'a', 0);
      add("arms", -1.1, 11.8, -1.1, 2.2, 0.3, 2.2, 'g', 0);
      add("arms", -3.05, 5.9, -1.7, 0.7, 3.2, 3.4, 's', 0);           // the plate the turbine sits in
      add("arms", -1.3, 6.5, -2.9, 2.6, 2, 0.6, 'p', 0);              // the front, with three lit slits
      add("arms", -1, 6.75, -3.02, 2, 0.3, 0.3, 'g', 0);
      add("arms", -1, 7.35, -3.02, 2, 0.3, 0.3, 'g', 0);
      add("arms", -1, 7.95, -3.02, 2, 0.3, 0.3, 'g', 0);
      add("arms", -1.7, 5.2, 2.5, 1.2, 4, 1, 'a', 0);                 // two fuel cells behind
      add("arms", 0.5, 5.2, 2.5, 1.2, 4, 1, 'a', 0);
      add("arms", -1.75, 6.4, 2.45, 3.5, 0.4, 1.2, 'd', 0);
      // the boot
      add("legs", -2.35, 6.9, -2.4, 4.45, 4.4, 4.8, 'd', 0);
      add("legs", -2.7, 6, -2.75, 4.9, 1.2, 5.5, 's', 0);
      add("legs", -2.55, 7.2, -2.6, 4.7, 0.45, 5.2, 'a', 0);
      add("legs", -2.6, 11, -3.3, 4.8, 1.1, 6.1, 's', 0);             // sole
      add("legs", -2.3, 10, -3.35, 4.2, 1.2, 1.7, 'a', -8);           // toe cap
      add("legs", -1.6, 7.3, -3, 3, 3, 0.8, 's', -5);                 // shin
      add("legs", -0.4, 7.7, -3.2, 0.6, 2.2, 0.4, 'g', -5);
      add("legs", -3, 7.6, -1.6, 0.7, 3, 3.2, 's', 0);                // turbine plate
      add("legs", -1.3, 7.2, 2.3, 2.5, 3.6, 1.2, 's', 6);             // heel jet
      add("legs", -0.95, 10.6, 2.5, 1.8, 0.8, 1, 'a', 0);
      add("legs", -0.65, 11.25, 2.65, 1.2, 0.3, 0.7, 'g', 0);
      add("legs", -1.6, 11.9, -1.7, 3, 0.5, 3.4, 'd', 0);
      add("legs", -1.1, 12.25, -1.2, 2, 0.3, 2.4, 'g', 0);
      // what holds the core on the chest: small, so the avatar stays in sight
      add("body", -1.9, 1.7, -2.75, 3.8, 3.8, 0.7, 'd', 0);
      for (int i = 0; i < 4; i++) {
         add("body", i % 2 == 0 ? -2.3 : 1.1, i < 2 ? 1.3 : 4.7, -3, 1.2, 1.2, 0.9, i % 2 == (i < 2 ? 0 : 1) ? 'a' : 's', 0);
      }
   }

   private static ModelPart empty() {
      return new ModelPart(new ArrayList<>(), new HashMap<>());
   }

   private static java.util.Map<String, ModelPart> in(ModelPart p) {
      return ((ModelPartAccessor)(Object)p).skyforge$children();
   }

   private static void spare(ModelPart to, double x, double y, double z, double w, double h, double d, char paint) {
      ScratchModel.leaf(to, new Shape.Plate("x", (float)x, (float)y, (float)z, (float)w, (float)h, (float)d, paint, 0, 0, 0, false));
   }

   public static void dress(SuitModel m, EquipmentSlot slot, HardSurface.Lights lights) {
      for (ModelPart p : new ModelPart[]{m.body, m.rightArm, m.leftArm, m.rightLeg, m.leftLeg}) {
         ((ModelPartAccessor)(Object)p).skyforge$setCubes(new ArrayList<>());
         in(p).clear();
      }
      ScratchModel.dress(m, slot, PLATES, lights, "jet", -1);
      if (slot != EquipmentSlot.CHEST && slot != EquipmentSlot.FEET) {
         return;
      }
      boolean hand = slot == EquipmentSlot.CHEST;
      for (int side = -1; side <= 1; side += 2) {
         ModelPart limb = hand ? side < 0 ? m.rightArm : m.leftArm : side < 0 ? m.rightLeg : m.leftLeg, kit = empty(), fan = empty(), flap = empty(), back = empty();
         in(kit).putAll(in(limb));
         in(limb).clear();
         in(limb).put("kit", kit);
         // the turbine: a dark well, a ring, four blades and a lit hub, on the outside of the limb
         float out = (hand ? 4.15F : 3.1F) * side, y = hand ? 5.5F : 9.1F;
         fan.setPos(out, y, 0);
         spare(fan, -0.15, -1.2, -0.22, 0.45, 2.4, 0.44, 'p');
         spare(fan, -0.15, -0.22, -1.2, 0.45, 0.44, 2.4, 'p');
         spare(fan, -0.3, -0.45, -0.45, 0.6, 0.9, 0.9, 'g');
         in(kit).put("fan", fan);
         ModelPart rim = empty();
         rim.setPos(out - 0.1F * side, y, 0);
         spare(rim, -0.25, -1.65, -1.25, 0.5, 0.4, 2.5, 'a');
         spare(rim, -0.25, 1.25, -1.25, 0.5, 0.4, 2.5, 'a');
         spare(rim, -0.25, -1.25, -1.65, 0.5, 2.5, 0.4, 'a');
         spare(rim, -0.25, -1.25, 1.25, 0.5, 2.5, 0.4, 'a');
         in(kit).put("rim", rim);
         // flaps that lie flat until there is thrust
         flap.setPos((hand ? 1 : 0) * side, hand ? 7.2F : 8, hand ? -2.7F : -2.7F);
         back.setPos((hand ? 1 : 0) * side, hand ? 2.9F : 7.2F, hand ? 3.4F : 3.3F);
         if (hand) {
            spare(flap, -2, 0, -0.3, 4, 1.5, 0.4, 's');
            spare(flap, -1.4, 0.55, -0.45, 2.8, 0.35, 0.3, 'a');
         }
         spare(back, -0.3, -0.2, -0.2, 0.6, hand ? 4.2 : 3, 1, 'p');
         spare(back, -0.15, 0.4, 0.75, 0.3, hand ? 3 : 2, 0.25, 'g');
         in(kit).put("flap", flap);
         in(kit).put("back", back);
      }
   }

   private static boolean padded(LivingEntity e, EquipmentSlot slot) {
      ItemStack s = e.getItemBySlot(slot);
      return s.getItem() instanceof ArmorItem && !(s.getItem() instanceof dev.skyforge.suit.SuitArmorItem);
   }

   /** Called each time one of them is about to be drawn: sizes it for the arm or leg that is inside it and moves its parts. */
   public static void fit(SuitModel m, LivingEntity wearer, EquipmentSlot slot) {
      boolean hand = slot == EquipmentSlot.CHEST;
      if (!hand && slot != EquipmentSlot.FEET) {
         return;
      }
      boolean thin = hand && wearer instanceof AbstractClientPlayer p && p.getSkin().model() == PlayerSkin.Model.SLIM, over = padded(wearer, slot) || !hand && padded(wearer, EquipmentSlot.LEGS);
      float push = Mth.clamp(Fx.of(wearer).throttle, 0, 1), time = (wearer.tickCount + Minecraft.getInstance().getTimer().getGameTimeDeltaPartialTick(false)) % 10000;
      float grow = over ? 1.2F : 1, wide = grow * (thin ? 0.8F : 1);
      for (int side = -1; side <= 1; side += 2) {
         ModelPart limb = hand ? side < 0 ? m.rightArm : m.leftArm : side < 0 ? m.rightLeg : m.leftLeg, kit = in(limb).get("kit");
         if (kit == null) {
            continue;
         }
         float middle = hand ? side : 0, real = hand && thin ? side * 0.5F : middle;       // where the kit's middle is, and where the arm's is
         kit.xScale = wide;
         kit.zScale = grow;
         kit.x = real - middle * wide;
         kit.y = hand ? 0.7F : 0;
         in(kit).get("fan").xRot = time * (0.05F + 0.9F * push) * side;
         in(kit).get("flap").xRot = -0.75F * push;
         in(kit).get("back").xRot = (hand ? 0.55F : 0.5F) * push;
      }
   }
}
