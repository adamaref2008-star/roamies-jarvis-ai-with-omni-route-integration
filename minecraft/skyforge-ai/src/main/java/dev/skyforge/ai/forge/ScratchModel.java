package dev.skyforge.ai.forge;

import dev.skyforge.ai.motion.Motion;
import dev.skyforge.client.Fx;
import dev.skyforge.client.HardSurface;
import dev.skyforge.client.SuitModel;
import dev.skyforge.mixin.ModelPartAccessor;
import dev.skyforge.suit.Suit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeDeformation;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.HumanoidArm;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;

/** Builds the 3D body of a suit that was designed from nothing. Render thread only. */
public final class ScratchModel {
   private static final Map<String, Object[]> MADE = new HashMap<>();

   private ScratchModel() {
   }

   /** The suit's own body, posed for its wearer, or null when it uses a stock one. */
   public static SuitModel of(Suit suit, EquipmentSlot slot, LivingEntity wearer) {
      Blueprint b = Forge.of(suit);
      if (b == null || b.shape == null) {
         return null;
      }
      Object[] made = MADE.get(suit.id + slot);
      if (made == null || made[0] != b) {
         SuitModel body = build(b.shape, slot, lights(suit));
         made = new Object[]{b, body, ((ModelPartAccessor)(Object)body.body).skyforge$children().get("wing1")};
         MADE.put(suit.id + slot, made);
      }
      SuitModel m = (SuitModel)made[1];
      Fx.State s = Fx.of(wearer);
      if (made[2] != null) {
         float partial = Minecraft.getInstance().getTimer().getGameTimeDeltaPartialTick(false);
         float[] w = wearer instanceof Player && wearer.level() == Minecraft.getInstance().level ? Motion.of(wearer).flight.wings(partial) : new float[]{1.38F, -0.22F, 0.12F};
         for (int side = 1; side >= -1; side -= 2) {
            ModelPart wing = ((ModelPartAccessor)(Object)m.body).skyforge$children().get("wing" + side);
            wing.yRot = w[0] * side;
            wing.zRot = w[1] * side;
            wing.getChild("tip").yRot = w[2] * side;
         }
      }
      boolean right = wearer.getMainArm() == HumanoidArm.RIGHT;
      m.articulate(s.visor, right ? s.curl : 0.45F, right ? 0.45F : s.curl, s.flaps);
      return m;
   }

   private static HardSurface.Lights lights(Suit suit) {
      Skins.file(suit.id + "_glow");                // paints it, and notes which spots shine
      return Skins.lit(suit.id);
   }

   /** How far a lean body is drawn in, for the part being made: middle, across, down, deep, and a step towards the body. Null otherwise. */
   private static boolean lean;

   private static float[] draw(String on) {
      return on.equals("head") ? new float[]{0, 0.88F, 0.93F, 0.9F, 0} : on.contains("arm") ? new float[]{1, 0.8F, 1, 0.8F, 0.55F} : on.contains("leg") ? new float[]{0, 0.86F, 1, 0.82F, 0} : new float[]{0, 0.9F, 1, 0.8F, 0};
   }

   /** A curve drawn in by as much, so the shell stays under its plates. */
   private static HardSurface.Profile curve(HardSurface.Profile of, String on) {
      if (!lean) {
         return of;
      }
      float[] k = draw(on);
      boolean waist = on.equals("body");
      return new HardSurface.Profile() {
         private float in(float y) {                 // the waist: narrowest just above the belt
            return waist ? 1 - 0.13F * Math.max(0, 1 - Math.abs(y - 7.5F) / 4) : 1;
         }

         public float x(float y) {
            return of.x(y) * k[1] * in(y);
         }

         public float z(float y) {
            return of.z(y) * k[3] * in(y);
         }

         public float centreX() {
            return of.centreX();
         }
      };
   }

   private static SuitModel build(Shape s, EquipmentSlot slot, HardSurface.Lights lights) {
      lean = s.lean;
      try {
         return made(s, slot, lights);
      } finally {
         lean = false;
      }
   }

   private static SuitModel made(Shape s, EquipmentSlot slot, HardSurface.Lights lights) {
      SuitModel m = SuitModel.create(Suit.VANGUARD, slot);
      if (s.square) {
         return square(s, slot, m);
      }
      for (ModelPart p : new ModelPart[]{m.head, m.body, m.rightArm, m.leftArm, m.rightLeg, m.leftLeg}) {
         strip(p);
      }
      float g = s.bulk, thin = Math.min(g, 0.6F);
      switch (slot) {
         case HEAD -> {
            shell(m.head, box(0, 0, -4, -8, -4, 8, 8, 8, 0.55F), curve(HardSurface.HELMET, "head"), lights);
            if (lean) {
               ModelPart visor = m.head.getChild("visor");
               visor.xScale = 0.88F;
               visor.yScale = 0.93F;
               visor.zScale = 0.9F;
               visor.y *= 0.93F;
               visor.z *= 0.9F;
            }
         }
         case CHEST -> {
            shell(m.body, box(32, 0, -4, 0, -2, 8, 12, 4, 0.2F + g).texOffs(96, 32).addBox(-2, 1.2F, -2.75F - g, 4, 4.6F, 0.6F)
               .texOffs(96, 32).addBox(-3.4F, 1.6F, 2.1F + g, 6.8F, 6, 1.4F), curve(HardSurface.TORSO, "body"), lights);
            shell(m.rightArm, box(56, 0, -3, -2, -2, 4, 12, 4, 0.2F + thin).texOffs(0, 48).addBox(-2, 10.2F + thin, -1, 2, 0.5F, 2), curve(HardSurface.arm(true), "arms"), lights);
            if (lean) {
               shift(m.rightArm, 0.55F);
            };
            shell(m.leftArm, box(56, 0, -1, -2, -2, 4, 12, 4, 0.2F + thin).texOffs(0, 48).addBox(0, 10.2F + thin, -1, 2, 0.5F, 2), curve(HardSurface.arm(false), "arms"), lights);
            if (lean) {
               shift(m.leftArm, -0.55F);
            };
         }
         case LEGS -> {
            shell(m.body, box(104, 0, -4, 9, -2, 8, 3, 4, 0.28F + g), curve(HardSurface.TORSO, "body"), lights);
            shell(m.rightLeg, box(72, 0, -2, 0, -2, 4, 12, 4, 0.16F + thin * 0.8F), curve(HardSurface.LEG, "legs"), lights);
            shell(m.leftLeg, box(72, 0, -2, 0, -2, 4, 12, 4, 0.16F + thin * 0.8F), curve(HardSurface.LEG, "legs"), lights);
         }
         default -> {
            for (ModelPart leg : new ModelPart[]{m.rightLeg, m.leftLeg}) {
               shell(leg, box(88, 0, -2, 6, -2, 4, 6, 4, 0.36F + thin).texOffs(96, 32).addBox(-1.6F, 11.9F + thin, -1.6F, 3.2F, 0.7F, 3.2F)
                  .texOffs(0, 48).addBox(-1, 12.3F + thin, -1, 2, 0.5F, 2), curve(HardSurface.LEG, "legs"), lights);
            }
         }
      }
      wings(s, slot, m);
      dress(m, slot, s.plates, lights);
      return m;
   }

   /** The same body in straight boxes: what the designer's own preview shows, and what a picture was painted for. */
   private static SuitModel square(Shape s, EquipmentSlot slot, SuitModel m) {
      for (ModelPart p : new ModelPart[]{m.head, m.body, m.rightArm, m.leftArm, m.rightLeg, m.leftLeg}) {
         strip(p);
      }
      float g = s.bulk, thin = Math.min(g, 0.6F);
      switch (slot) {
         case HEAD -> {
            flat(m.head, box(0, 0, -4, -8, -4, 8, 8, 8, 0.55F));
            flat(m.head.getChild("visor"), box(0, 16, -4, 0, -0.62F, 8, 7, 1, 0.1F));
         }
         case CHEST -> {
            flat(m.body, box(32, 0, -4, 0, -2, 8, 12, 4, 0.2F + g));
            flat(m.rightArm, box(56, 0, -3, -2, -2, 4, 12, 4, 0.2F + thin));
            flat(m.leftArm, CubeListBuilder.create().texOffs(56, 0).mirror().addBox(-1, -2, -2, 4, 12, 4, new CubeDeformation(0.2F + thin)));
         }
         case LEGS -> {
            flat(m.body, box(104, 0, -4, 9, -2, 8, 3, 4, 0.28F + g));
            flat(m.rightLeg, box(72, 0, -2, 0, -2, 4, 12, 4, 0.16F + thin * 0.8F));
            flat(m.leftLeg, CubeListBuilder.create().texOffs(72, 0).mirror().addBox(-2, 0, -2, 4, 12, 4, new CubeDeformation(0.16F + thin * 0.8F)));
         }
         default -> {
            flat(m.rightLeg, box(88, 0, -2, 6, -2, 4, 6, 4, 0.36F + thin));
            flat(m.leftLeg, CubeListBuilder.create().texOffs(88, 0).mirror().addBox(-2, 6, -2, 4, 6, 4, new CubeDeformation(0.36F + thin)));
         }
      }
      wings(s, slot, m);
      dress(m, slot, s.plates, null);
      if (!s.kit.isEmpty()) {
         Detail.dress(m, s.kit, slot, null, -1);
      }
      return m;
   }

   private static void flat(ModelPart to, CubeListBuilder cubes) {
      ((ModelPartAccessor)(Object)to).skyforge$setCubes(new ArrayList<>(((ModelPartAccessor)(Object)bake(cubes, PartPose.ZERO)).skyforge$cubes()));
   }

   private static void wings(Shape s, EquipmentSlot slot, SuitModel m) {
      float g = s.bulk;
      if (slot == EquipmentSlot.CHEST && s.plates.stream().anyMatch(p -> p.on().startsWith("wing"))) {
         for (int side = 1; side >= -1; side -= 2) {
            ModelPart wing = new ModelPart(new ArrayList<>(), new HashMap<>()), tip = new ModelPart(new ArrayList<>(), new HashMap<>());
            wing.setPos(-1.4F * side, 2.5F, 3 + g);
            tip.setPos(-11 * side, 0, 0);
            ((ModelPartAccessor)(Object)wing).skyforge$children().put("tip", tip);
            ((ModelPartAccessor)(Object)m.body).skyforge$children().put("wing" + side, wing);
         }
      }
   }

   /** Puts the plates that belong to this piece on a body. */
   public static void dress(SuitModel m, EquipmentSlot slot, Iterable<Shape.Plate> plates, HardSurface.Lights lights) {
      dress(m, slot, plates, lights, "made", -1);
   }

   /** One piece of a suit that nobody wears or moves, for its picture. */
   public static SuitModel fresh(Suit suit, EquipmentSlot slot) {
      Blueprint b = Forge.of(suit);
      SuitModel m = b != null && b.shape != null ? build(b.shape, slot, lights(suit)) : SuitModel.create(b == null || !b.art.isEmpty() ? suit : b.from(slot), slot);
      if (suit.nano() && slot == EquipmentSlot.CHEST) {
         m.form(dev.skyforge.suit.NanoForm.values()[0], 1);
      }
      m.articulate(0, 0.45F, 0.45F, 0);
      return m;
   }

   static void dress(SuitModel m, EquipmentSlot slot, Iterable<Shape.Plate> plates, HardSurface.Lights lights, String name, float curve) {
      int n = 0;
      for (Shape.Plate p : plates) {
         float mid = p.y() + p.h() / 2;
         String on = p.on();
         EquipmentSlot at = on.equals("head") ? EquipmentSlot.HEAD : on.contains("leg") ? (mid < 6 ? EquipmentSlot.LEGS : EquipmentSlot.FEET)
            : on.equals("body") && mid > 9.5F ? EquipmentSlot.LEGS : EquipmentSlot.CHEST;
         if (at != slot) {
            continue;
         }
         n++;
         switch (on) {
            case "head", "body" -> {
               ModelPart to = on.equals("head") ? m.head : m.body;
               plate(to, name + n, p, 0, 0, false, lights, bend(on, false, curve));
               if (p.mirror()) {
                  plate(to, name + n + "m", p, 0, 0, true, lights, bend(on, true, curve));
               }
            }
            case "wings", "wingtips" -> {
               for (int side = 1; side >= -1; side -= 2) {
                  ModelPart wing = ((ModelPartAccessor)(Object)m.body).skyforge$children().get("wing" + side);
                  plate(on.equals("wings") ? wing : wing.getChild("tip"), name + n, p, 0, 0, side < 0, lights, null);
               }
            }
            default -> {
               boolean arm = on.contains("arm");
               if (!on.startsWith("left")) {
                  plate(arm ? m.rightArm : m.rightLeg, name + n, p, arm ? -1 : 0, arm ? -2 : 0, false, lights, bend(on, false, curve));
               }
               if (!on.startsWith("right")) {
                  plate(arm ? m.leftArm : m.leftLeg, name + n, p, arm ? 1 : 0, arm ? -2 : 0, true, lights, bend(on, true, curve));
               }
            }
         }
      }
   }

   static void leaf(ModelPart to, Shape.Plate p) {
      plate(to, "leaf" + ((ModelPartAccessor)(Object)to).skyforge$children().size(), p, 0, 0, false, null, null);
   }

   private static void strip(ModelPart part) {
      ModelPartAccessor a = (ModelPartAccessor)(Object)part;
      a.skyforge$setCubes(new ArrayList<>());
      a.skyforge$children().forEach((name, child) -> {
         if (!name.equals("visor") && !name.equals("fingers")) {
            ((ModelPartAccessor)(Object)child).skyforge$setCubes(new ArrayList<>());
         }
      });
   }

   private static CubeListBuilder box(int u, int v, float x, float y, float z, float w, float h, float d, float grow) {
      return CubeListBuilder.create().texOffs(u, v).addBox(x, y, z, w, h, d, new CubeDeformation(grow));
   }

   private static ModelPart bake(CubeListBuilder cubes, PartPose pose) {
      MeshDefinition mesh = new MeshDefinition();
      mesh.getRoot().addOrReplaceChild("p", cubes, pose);
      return LayerDefinition.create(mesh, 128, 128).bakeRoot().getChild("p");
   }

   private static void shell(ModelPart to, CubeListBuilder cubes, HardSurface.Profile curve, HardSurface.Lights lights) {
      ModelPart p = bake(cubes, PartPose.ZERO);
      HardSurface.apply(p, curve, lights, false);
      ((ModelPartAccessor)(Object)to).skyforge$setCubes(new ArrayList<>(((ModelPartAccessor)(Object)p).skyforge$cubes()));
   }

   /** The shell of a slimmer arm, moved up against the body: it becomes a plate of its own, so that it can be somewhere else. */
   private static void shift(ModelPart arm, float by) {
      ModelPart shell = new ModelPart(new ArrayList<>(((ModelPartAccessor)(Object)arm).skyforge$cubes()), new HashMap<>());
      shell.x = by;
      ((ModelPartAccessor)(Object)arm).skyforge$setCubes(new ArrayList<>());
      ((ModelPartAccessor)(Object)arm).skyforge$children().put("shell", shell);
   }

   private static void fit(ModelPart made, Shape.Plate p, boolean flip) {
      if (!lean || p.on().startsWith("wing")) {
         return;
      }
      float[] k = draw(p.on());
      float side = flip ? -1 : 1, mid = -k[0] * side;
      made.x = mid + (made.x - mid) * k[1] + k[4] * side;
      made.y *= k[2];
      made.z *= k[3];
      made.xScale = k[1];
      made.yScale = k[2];
      made.zScale = k[3];
   }

   private static HardSurface.Profile bend(String on, boolean left, float curve) {
      if (curve < 0) {
         return null;
      }
      float limb = Math.min(curve, 1.25F);
      return on.equals("head") ? HardSurface.HELMET.blend(limb) : on.equals("body") ? HardSurface.TORSO.blend(curve) : on.contains("arm") ? HardSurface.arm(!left).blend(limb) : HardSurface.LEG.blend(limb);
   }

   private static void plate(ModelPart to, String name, Shape.Plate p, float dx, float dy, boolean flip, HardSurface.Lights lights, HardSurface.Profile bend) {
      float cx = p.x() + p.w() / 2, cy = p.y() + p.h() / 2, cz = p.z() + p.d() / 2, side = flip ? -1 : 1;
      int[] paint = switch (p.paint()) {
         case 's' -> new int[]{32, 32};
         case 'a' -> new int[]{64, 32};
         case 'd' -> new int[]{96, 32};
         case 'g' -> new int[]{0, 48};
         case '1' -> new int[]{32, 48};
         case '2' -> new int[]{64, 48};
         case '3' -> new int[]{96, 48};
         default -> new int[]{0, 32};
      };
      if (bend != null && p.rx() == 0 && p.ry() == 0 && p.rz() == 0) {
         // where the body curves in or out, whatever lies on it does too
         ModelPart on = bake(CubeListBuilder.create().texOffs(paint[0], paint[1]).addBox(cx * side + dx - p.w() / 2, p.y() + dy, p.z(), p.w(), p.h(), p.d()), PartPose.ZERO);
         HardSurface.apply(on, bend, lights, false);
         ((ModelPartAccessor)(Object)to).skyforge$children().put(name, on);
         return;
      }
      ModelPart made = bake(CubeListBuilder.create().texOffs(paint[0], paint[1]).addBox(-p.w() / 2, -p.h() / 2, -p.d() / 2, p.w(), p.h(), p.d()),
         PartPose.offsetAndRotation(cx * side + dx, cy + dy, cz, p.rx() * Mth.DEG_TO_RAD, p.ry() * side * Mth.DEG_TO_RAD, p.rz() * side * Mth.DEG_TO_RAD));
      if (lights != null) {
         HardSurface.apply(made, null, lights, false);
      }
      fit(made, p, flip);
      ((ModelPartAccessor)(Object)to).skyforge$children().put(name, made);
   }
}
