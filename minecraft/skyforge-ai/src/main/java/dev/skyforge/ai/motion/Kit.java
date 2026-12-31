package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.gear.Stance;
import dev.skyforge.ai.gear.Stance.Shape;
import dev.skyforge.client.Draw;
import dev.skyforge.client.gfx.Gfx;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.RenderLayerParent;
import net.minecraft.client.renderer.entity.layers.RenderLayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;

/** The plates a suit unfolds for each shape. Every one has a hinge or a rail, and they go one after another, not all at once. */
public final class Kit<T extends LivingEntity, M extends HumanoidModel<T>> extends RenderLayer<T, M> {
   private static final int SHAPES = Shape.values().length;
   private static final Map<Integer, Kit.Now> ALL = new HashMap<>();

   private static final class Now {
      final float[] open = new float[SHAPES], old = new float[SHAPES];
      float spin, spinOld, kick;
      int fired;
   }

   Kit(RenderLayerParent<T, M> parent) {
      super(parent);
   }

   static void clear() {
      ALL.clear();
   }

   /** The game widens or narrows the view with walking speed. Bracing in place is not a reason to zoom in. */
   static void view(net.neoforged.neoforge.client.event.ComputeFovModifierEvent e) {
      float walk = Stance.shape(e.getPlayer()).walk, base = e.getPlayer().getAbilities().getWalkingSpeed();
      if (walk == 0 || base == 0) {
         return;
      }
      if (walk <= -1) {
         e.setNewFovModifier(1);
         return;
      }
      float speed = (float)e.getPlayer().getAttributeValue(net.minecraft.world.entity.ai.attributes.Attributes.MOVEMENT_SPEED);
      e.setNewFovModifier(e.getNewFovModifier() * (speed / (1 + walk) / base + 1) / (speed / base + 1));
   }

   static void tick(Minecraft mc) {
      ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      for (Player p : mc.level.players()) {
         Shape s = Stance.shape(p);
         Now n = ALL.get(p.getId());
         if (n == null) {
            if (s == Shape.STANDARD) {
               continue;
            }
            ALL.put(p.getId(), n = new Now());
         }
         float sum = 0;
         // the old shape is mostly away before the new one comes out
         float busy = 0;
         for (int i = 1; i < SHAPES; i++) {
            busy = Math.max(busy, i == s.ordinal() ? 0 : n.open[i]);
         }
         for (int i = 1; i < SHAPES; i++) {
            n.old[i] = n.open[i];
            n.open[i] = Mth.clamp(n.open[i] + (i == s.ordinal() ? busy < 0.45F ? 0.06F : 0 : -0.1F), 0, 1);
            sum += n.open[i];
         }
         n.spinOld = n.spin;
         boolean fire = Mech.firing(p);
         n.fired = fire ? n.fired + 1 : 0;
         n.kick = fire && s == Shape.SIEGE && n.fired % 11 == 1 ? 1 : n.kick * 0.72F;
         n.spin += fire ? 0.55F : 0.04F;
         if (sum == 0) {
            ALL.remove(p.getId());
         }
      }
   }

   /** How dark a suit has gone, 0 to 1: stealth puts its lights out. */
   /** How dark the suit being painted right now is; only set while its gloss is drawn. */
   public static float coat;

   public static int shade(int argb, float dark) {
      return net.minecraft.util.FastColor.ARGB32.multiply(argb, net.minecraft.util.FastColor.ARGB32.colorFromFloat(1, 1 - 0.8F * dark, 1 - 0.78F * dark, 1 - 0.74F * dark));
   }

   public static float dark(LivingEntity e) {
      Now n = ALL.get(e.getId());
      return n == null ? 0 : n.open[Shape.STEALTH.ordinal()];
   }

   /** Plate {@code order} (0 to 1) of a shape that is {@code k} open, with a small overshoot as it locks. */
   private static float due(float k, float order) {
      float t = Mth.clamp(k * 1.8F - order * 0.8F, 0, 1);
      float b = t - 1;
      return t <= 0 ? 0 : 1 + 2.2F * b * b * b + 1.2F * b * b;
   }

   @Override
   public void render(PoseStack pose, MultiBufferSource buffers, int light, T e, float limbSwing, float limbAmount, float partial, float age, float headYaw, float headPitch) {
      if (!(e instanceof Player p) || e.isInvisible()) {
         return;
      }
      Strider.draw(pose, buffers, light, p, getParentModel(), partial, age);
      Wings.draw(pose, buffers, light, p, getParentModel().body, partial, age);
      GoliathLook.draw(pose, buffers, light, p, getParentModel(), partial, age, false);
      Now n = ALL.get(p.getId());
      if (n == null) {
         return;
      }
      float[] k = new float[SHAPES];
      for (int i = 1; i < SHAPES; i++) {
         k[i] = Mth.lerp(partial, n.old[i], n.open[i]);
      }
      Mech.Paint paint = Mech.paint(p);
      float spin = Mth.lerp(partial, n.spinOld, n.spin), pulse = 0.8F + 0.2F * Mth.sin(age * 0.2F);
      var b = getParentModel();
      for (int round = 0; round < 2; round++) {
         Mech m = new Mech(pose, buffers, light, round == 1);
         for (int side = -1; side <= 1; side += 2) {
            ModelPart arm = side < 0 ? b.rightArm : b.leftArm, leg = side < 0 ? b.rightLeg : b.leftLeg;
            if (k[1] > 0) {
               assault(m, b.body, arm, side, k[1], paint, pulse, Mech.firing(p));
            }
            if (k[2] > 0) {
               swift(m, b.body, arm, leg, side, k[2], 1 - Wings.out(p, partial), paint, pulse, age);
            }
            if (k[3] > 0) {
               guardian(m, b.body, arm, leg, side, k[3], paint, pulse);
            }
            if (k[4] > 0) {
               siege(m, b.body, arm, leg, side, k[4], paint, pulse, spin, n.kick);
            }
            if (k[5] > 0) {
               stealth(m, b.body, arm, leg, side, k[5], paint);
            }
            if (k[6] > 0) {
               overdrive(m, b.body, arm, leg, side, k[6], paint, age);
            }
         }
      }
      if (k[5] > 0 && k[5] < 1) {
         sweep(pose, Gfx.energy(buffers), k[5], paint.glow() & 0xFFFFFF);
      }
      if (k[6] > 0) {
         surge(pose, Gfx.energy(buffers), b, k[6], age, paint.glow() & 0xFFFFFF);
      }
      if (k[3] > 0.7F) {
         shields(pose, Gfx.energy(buffers), (k[3] - 0.7F) / 0.3F, age, paint.glow() & 0xFFFFFF);
      }
   }

   private static void on(Mech m, ModelPart part, Runnable draw) {
      m.pose().pushPose();
      part.translateAndRotate(m.pose());
      draw.run();
      m.pose().popPose();
   }

   private static void go(Mech m, float x, float y, float z) {
      m.pose().translate(x / 16, y / 16, z / 16);
   }

   /** Launchers swing up over the shoulders, the forearms part round a hot rail, vents open on the chest. */
   private static void assault(Mech m, ModelPart body, ModelPart arm, int side, float k, Mech.Paint paint, float pulse, boolean firing) {
      on(m, body, () -> {
         float up = due(k, 0);
         go(m, side * 5.4F, 1.2F, 3.4F);
         m.pose().mulPose(Axis.XP.rotationDegrees(-128 * (1 - up)));
         m.box(-0.7F, -1.4F, -1.2F, 0.7F, 0.6F, 0.8F, 1, Mech.DARK);
         float w = 2.1F, long_ = 5.6F * due(k, 0.35F);
         m.box(-w, -4.6F, -2.6F - long_ * 0.55F, w, -1.2F, 1.4F, 1, paint.main());
         m.box(-w + 0.4F, -5.1F, -1.8F, w - 0.4F, -4.5F, 1, 1, paint.trim());
         for (int i = 0; i < 4; i++) {
            float x = i % 2 == 0 ? -1 : 1, y = i < 2 ? -3.75F : -2.05F, z = -2.7F - long_ * 0.55F;
            m.box(x - 0.68F, y - 0.68F, z - 0.35F, x + 0.68F, y + 0.68F, z + 0.2F, 1, Mech.DARK);
            m.lamp(x - 0.34F, y - 0.34F, z - 0.5F, x + 0.34F, y + 0.34F, z - 0.3F, 0xFFFF7A3C, due(k, 0.6F) * pulse);
         }
      });
      on(m, body, () -> {
         for (int i = 0; i < 3; i++) {
            float o = due(k, 0.3F + i * 0.2F);
            m.pose().pushPose();
            go(m, side * 2.6F, 2.6F + i * 1.7F, -3.2F);
            m.pose().mulPose(Axis.ZP.rotationDegrees(side * 16));
            m.pose().mulPose(Axis.XP.rotationDegrees(-48 * o));
            m.box(-1.3F, 0, -0.35F, 1.3F, 1.2F, 0, 1, paint.trim());
            m.lamp(-1.1F, 0.2F, 0.02F, 1.1F, 1, 0.2F, paint.glow(), o * pulse);
            m.pose().popPose();
         }
      });
      on(m, arm, () -> {
         float o = due(k, 0.45F), x = side * 1;                                // the middle of the arm
         for (int f = -1; f <= 1; f += 2) {
            float a = x + f * (2.9F + 0.75F * o);
            m.box(a - 0.4F, 4.2F, -2.3F, a + 0.4F, 10.2F, 2.3F, 0.85F, paint.main());
            m.piston(new org.joml.Vector3f((x + f * 2.2F) / 16, 5.4F / 16, 0.14F), new org.joml.Vector3f(a / 16, 5.4F / 16, 0.14F), new org.joml.Vector3f(0, 1, 0), 0.5F, 0.3F);
         }
         m.box(x - 0.9F, 3.6F, -3.2F - 0.8F * o, x + 0.9F, 10.6F, -2.6F, 0.9F, Mech.DARK);
         m.lamp(x - 0.3F, 4.2F, -3.45F - 0.8F * o, x + 0.3F, 10, -3.1F - 0.8F * o, paint.glow(), o * (firing ? 1 : 0.6F * pulse));
      });
   }

   /** Fins off the back and the calves, shoulders drawn to a point. */
   private static void swift(Mech m, ModelPart body, ModelPart arm, ModelPart leg, int side, float k, float fins, Mech.Paint paint, float pulse, float age) {
      on(m, body, () -> {
         if (fins < 0.05F) {                      // wings are out: no room for these
            return;
         }
         m.box(side < 0 ? -2.6F : 0, 1.2F, 2.8F, side < 0 ? 0 : 2.6F, 6.6F, 3.9F, 0.8F, Mech.DARK);
         for (int i = 0; i < 3; i++) {
            float o = due(k * fins, i * 0.25F), flick = Mth.sin(age * 0.5F + i) * 1.2F * o;
            m.pose().pushPose();
            go(m, side * 1.8F, 2.2F + i * 1.7F, 3.6F);
            m.pose().mulPose(Axis.XP.rotationDegrees(32 * o));
            m.pose().mulPose(Axis.ZP.rotationDegrees(side * -(10 + o * (128 - i * 32)) + flick));
            float l = (17 - i * 3.4F) * (0.45F + 0.55F * o);
            m.box(-1.8F, 0, -0.4F, 1.8F, l, 0.4F, 0.3F, i == 1 ? paint.trim() : paint.main());
            m.box(-0.5F, -0.6F, -0.6F, 0.5F, 1, 0.6F, 1, Mech.DARK);
            m.lamp(-0.22F, 1.4F, 0.2F, 0.22F, l * 0.86F, 0.5F, paint.glow(), o * pulse);
            m.pose().popPose();
         }
      });
      on(m, arm, () -> {
         float o = due(k, 0.3F);
         go(m, side * 2.2F, -2.6F, 0.4F);
         m.pose().mulPose(Axis.XP.rotationDegrees(-90 - 18 * o));
         m.box(-2, -2.4F, -0.5F, 2, 2 + 5 * o, 0.5F, 0.25F, paint.main());
      });
      on(m, leg, () -> {
         float o = due(k, 0.5F);
         go(m, side * 2.6F, 5.4F, 1.4F);
         m.pose().mulPose(Axis.XP.rotationDegrees(-152 + 34 * (1 - o)));
         m.box(-0.45F, -2.6F, -1.6F, 0.45F, 6 * o, 1.6F, 0.2F, paint.trim());
         m.lamp(-0.5F, -1.6F, -0.25F, 0.5F, 1.6F * o, 0.25F, paint.glow(), 0.8F * o * pulse);
      });
   }

   /** Slabs: over the shoulders in two layers, doors on the chest, a skirt. */
   private static void guardian(Mech m, ModelPart body, ModelPart arm, ModelPart leg, int side, float k, Mech.Paint paint, float pulse) {
      on(m, arm, () -> {
         float o = due(k, 0), low = due(k, 0.3F);
         go(m, side * 3.8F, -2.6F, 0);
         m.pose().mulPose(Axis.ZP.rotationDegrees(side * (82 * (1 - o) - 9 * o)));
         m.box(-0.7F, -0.6F, -3.6F, 0.7F, 5, 3.6F, 0.94F, paint.main());
         m.box(-0.95F, 0.4F, -2.4F, 0.95F, 1.4F, 2.4F, 1, paint.trim());
         float y = 5 * low;
         m.box(side * 0.5F - 0.45F, y - 0.8F, -3.2F, side * 0.5F + 0.45F, y + 4, 3.2F, 0.78F, paint.trim());
         m.lamp(side * 0.75F - 0.3F, 2, -1.9F, side * 0.75F + 0.3F, 2.5F, 1.9F, paint.glow(), o * pulse);
      });
      on(m, body, () -> {
         float o = due(k, 0.35F);
         go(m, side * 5, 0.8F, -2.9F);
         m.pose().mulPose(Axis.YP.rotationDegrees(side * 112 * (1 - o)));
         float in = -side * 3.3F;
         m.box(Math.min(0, in), 0, -1.1F, Math.max(0, in), 5.6F, 0, 0.92F, paint.main());
         m.box(Math.min(0, in) + 0.5F, 5.9F, -0.9F, Math.max(0, in) - 0.5F, 8.4F, 0, 0.9F, paint.trim());
         m.lamp(in - side * 0.05F - 0.12F, 0.6F, -1.15F, in - side * 0.05F + 0.12F, 5, -0.4F, paint.glow(), o * pulse);
      });
      on(m, leg, () -> {
         float o = due(k, 0.55F);
         m.pose().pushPose();
         go(m, side * 2.5F, -0.6F, 0);
         m.pose().mulPose(Axis.ZP.rotationDegrees(side * -(4 + 9 * o)));
         m.box(-0.4F, 0, -2.4F, 0.4F, 6.4F * o, 2.4F, 0.8F, paint.main());
         m.pose().popPose();
         go(m, side * 0.2F, -0.4F, -2.8F);
         m.pose().mulPose(Axis.XP.rotationDegrees(-10 * o));
         m.box(-1.8F, 0, -0.4F, 1.8F, 5 * o, 0.3F, 0.7F, paint.trim());
      });
   }

   /** Locked down: two rotary cannons over the shoulders and struts driven into the ground. */
   private static void siege(Mech m, ModelPart body, ModelPart arm, ModelPart leg, int side, float k, Mech.Paint paint, float pulse, float spin, float kick) {
      on(m, body, () -> {
         float up = due(k, 0.1F), l = due(k, 0.45F);
         m.box(side < 0 ? -3.4F : 0, 0.6F, 2.8F, side < 0 ? 0 : 3.4F, 8.6F, 5.6F, 0.85F, Mech.DARK);
         m.piston(new org.joml.Vector3f(side * 2.8F / 16, 6F / 16, 5F / 16), new org.joml.Vector3f(side * 5.6F / 16, (1 - 3.4F * up) / 16, 4.4F / 16), new org.joml.Vector3f(0, 0, 1), 4.5F, 0.6F);
         go(m, side * 6, 0.4F - 3.8F * up, 3.2F);
         m.pose().mulPose(Axis.XP.rotationDegrees(-96 * (1 - up)));
         go(m, 0, 0, kick * 2.2F);
         m.box(-1.7F, -1.7F, -3, 1.7F, 1.7F, 3.2F, 1, paint.main());
         m.box(-1.2F, -2.2F, -1.6F, 1.2F, -1.6F, 2.4F, 1, paint.trim());
         m.pose().mulPose(Axis.ZP.rotation(spin * side));
         for (int i = 0; i < 3; i++) {
            double a = i * Math.PI * 2 / 3;
            float x = (float)Math.cos(a) * 0.85F, y = (float)Math.sin(a) * 0.85F;
            m.box(x - 0.42F, y - 0.42F, -3 - 7.5F * l, x + 0.42F, y + 0.42F, -2.8F, 1, Mech.STEEL);
            m.lamp(x - 0.24F, y - 0.24F, -3.2F - 7.5F * l, x + 0.24F, y + 0.24F, -2.9F - 7.5F * l, 0xFFFFB060, l * (0.35F + kick));
         }
         m.box(-1.4F, -1.4F, -3.6F - 5 * l, 1.4F, 1.4F, -2.8F - 5 * l, 1, Mech.DARK);
      });
      on(m, leg, () -> {
         float o = due(k, 0.4F);
         for (int i = 0; i < 2; i++) {
            float z = i == 0 ? 1 : -1;
            var from = new org.joml.Vector3f(side * 2.4F / 16, 5.4F / 16, z * 1.4F / 16);
            var to = new org.joml.Vector3f(side * (2.4F + 4.2F * o) / 16, (6 + 5.6F * o) / 16, z * (1.4F + 3.4F * o) / 16);
            m.piston(from, to, new org.joml.Vector3f(0, 0, 1), 3.4F, 0.7F);
            float x = to.x * 16, zz = to.z * 16;
            m.box(x - 1.3F, 11.2F * o, zz - 1.3F, x + 1.3F, 12.1F * o, zz + 1.3F, 1, paint.trim());
         }
         m.box(side * 2.4F - 0.7F, 4, -2.2F, side * 2.4F + 0.7F, 7.4F, 2.2F, 0.9F, paint.main());
         m.lamp(side * 3.15F - 0.1F, 5, -1.2F, side * 3.15F + 0.1F, 5.5F, 1.2F, paint.glow(), o * pulse);
      });
      on(m, arm, () -> {
         float o = due(k, 0.3F);
         m.box(side * 3.6F - 0.6F, -2.8F, -2.6F, side * 3.6F + 0.6F, -2.8F + 5.4F * o, 2.6F, 0.85F, paint.main());
      });
   }

   /** Matt slabs that lie flat and close every gap light could get out of. */
   private static void stealth(Mech m, ModelPart body, ModelPart arm, ModelPart leg, int side, float k, Mech.Paint paint) {
      int skin = Mech.shade(paint.main(), 0.2F), edge = 0xFF1A1E25;
      on(m, body, () -> {
         for (int i = 0; i < 3; i++) {
            float o = due(k, i * 0.2F), in = -side * (4.3F - i * 0.5F);
            m.pose().pushPose();
            go(m, side * (4.5F - i * 0.4F), 1 + i * 2.9F, -3.4F + i * 0.2F);
            m.pose().mulPose(Axis.YP.rotationDegrees(side * 100 * (1 - o)));
            m.pose().mulPose(Axis.XP.rotationDegrees(-7));
            m.box(Math.min(0, in), 0, -0.5F, Math.max(0, in), 2.7F, 0.1F, 0.86F, i == 1 ? edge : skin);
            m.pose().popPose();
         }
      });
      on(m, arm, () -> {
         float o = due(k, 0.25F);
         m.pose().pushPose();
         go(m, side * 3, -2.4F, 0);
         m.pose().mulPose(Axis.ZP.rotationDegrees(side * (60 * (1 - o) - 16)));
         m.box(-0.45F, -0.4F, -2.7F, 0.45F, 5.4F * o, 2.7F, 0.45F, skin);
         m.pose().popPose();
         m.box(side * 3.1F - 0.35F, 4.6F, -1.9F, side * 3.1F + 0.35F, 4.6F + 5.2F * o, 1.9F, 0.6F, edge);
      });
      on(m, leg, () -> {
         float o = due(k, 0.45F);
         m.box(side * 2.4F - 0.35F, 0.6F, -1.9F, side * 2.4F + 0.35F, 0.6F + 5 * o, 1.9F, 0.6F, skin);
         m.box(-1.9F, 5.2F, -3, 1.9F, 5.2F + 4 * o, -2.4F, 0.6F, edge);
      });
   }

   /** Everything the core has: vents thrown open, coils standing off the back, light pushing out of the seams. */
   private static void overdrive(Mech m, ModelPart body, ModelPart arm, ModelPart leg, int side, float k, Mech.Paint paint, float age) {
      float beat = 0.7F + 0.3F * Mth.sin(age * 0.55F);
      on(m, body, () -> {
         for (int i = 0; i < 3; i++) {                 // coils that slide out of the back and hum
            float o = due(k, i * 0.2F), x = side * (1.7F + i * 0.5F), y = 1.8F + i * 2.6F, z = 2.8F + (2.6F - i * 0.4F) * o;
            m.box(x - 0.9F, y - 0.8F, 2.4F, x + 0.9F, y + 0.8F, z, 0.9F, Mech.DARK);
            m.box(x - 1.15F, y - 1.05F, z - 0.8F, x + 1.15F, y + 1.05F, z, 1, paint.trim());
            m.lamp(x - 0.75F, y - 0.65F, z, x + 0.75F, y + 0.65F, z + 0.35F, paint.glow(), o * beat);
         }
         for (int i = 0; i < 2; i++) {                 // flaps down the ribs
            float o = due(k, 0.3F + i * 0.2F);
            m.pose().pushPose();
            go(m, side * 4.5F, 3.4F + i * 2.6F, -1.6F);
            m.pose().mulPose(Axis.ZP.rotationDegrees(-side * 44 * o));
            m.box(-0.3F, 0, -1.3F, 0.3F, 2.3F, 1.3F, 0.9F, paint.main());
            m.pose().popPose();
            m.lamp(side * 4.5F - 0.25F, 3.6F + i * 2.6F, -2.6F, side * 4.5F + 0.25F, 5.4F + i * 2.6F, -0.6F, 0xFFFFB060, o * beat);
         }
      });
      on(m, arm, () -> {
         float o = due(k, 0.35F), x = side;
         for (int f = -1; f <= 1; f += 2) {
            m.pose().pushPose();
            go(m, x, 4, f * 2.4F);
            m.pose().mulPose(Axis.XP.rotationDegrees(f * 24 * o));
            m.box(-1.7F, 0, -0.35F, 1.7F, 5.2F, 0.35F, 0.7F, paint.main());
            m.pose().popPose();
         }
         m.lamp(x - 2.35F, 4.4F, -1.2F, x + 2.35F, 5, 1.2F, paint.glow(), o * beat);
         m.lamp(x - 2.35F, 6.2F, -1.2F, x + 2.35F, 6.8F, 1.2F, paint.glow(), o * (1.4F - beat));
      });
      on(m, leg, () -> {
         float o = due(k, 0.5F);
         m.pose().pushPose();
         go(m, side * 0.2F, 5.6F, 2.3F);
         m.pose().mulPose(Axis.XP.rotationDegrees(30 * o));
         m.box(-1.6F, 0, -0.35F, 1.6F, 4.6F, 0.35F, 0.7F, paint.main());
         m.pose().popPose();
         m.lamp(-1.3F, 6, 2.05F, 1.3F, 9, 2.35F, 0xFFFFB060, o * beat);
      });
   }

   /** The line that runs down a suit as it goes dark. */
   private static void sweep(PoseStack pose, VertexConsumer vc, float k, int rgb) {
      pose.pushPose();
      pose.translate(0, -0.55F + 2.05F * k, 0);
      pose.mulPose(Axis.XP.rotationDegrees(90));
      float a = Mth.sin(k * Mth.PI);
      Draw.ring(vc, pose, 0.48F, 0.5F, 28, 0, 1, 0xFFFFFF, 0.9F * a);
      Draw.ring(vc, pose, 0.42F, 0.6F, 28, 0, 1, rgb, 0.3F * a);
      pose.popPose();
   }

   /** Rings turning against each other behind the back, and light crawling along arms and legs. */
   private static void surge(PoseStack pose, VertexConsumer vc, HumanoidModel<?> b, float k, float age, int rgb) {
      pose.pushPose();
      b.body.translateAndRotate(pose);
      pose.translate(0, 0.28F, 0.42F);
      for (int i = 0; i < 3; i++) {
         float r = (0.2F + i * 0.11F) * k;
         Draw.ring(vc, pose, r, r + 0.028F, 30, age * (i % 2 == 0 ? 0.16F : -0.11F) + i, 0.3F + 0.18F * i, rgb, 0.85F * k);
         Draw.ring(vc, pose, r + 0.007F, r + 0.018F, 30, age * (i % 2 == 0 ? 0.16F : -0.11F) + i, 0.3F + 0.18F * i, 0xFFFFFF, 0.7F * k);
         pose.translate(0, 0, 0.03F);
      }
      pose.popPose();
      for (int i = 0; i < 4; i++) {
         ModelPart part = i == 0 ? b.rightArm : i == 1 ? b.leftArm : i == 2 ? b.rightLeg : b.leftLeg;
         float side = i % 2 == 0 ? -1 : 1, x = side * (i < 2 ? 3.35F : 2.55F) / 16, top = (i < 2 ? -1 : 0.6F) / 16;
         pose.pushPose();
         part.translateAndRotate(pose);
         net.minecraft.world.phys.Vec3 at = new net.minecraft.world.phys.Vec3(x, top, 0);
         var dice = net.minecraft.util.RandomSource.create((long)(age / 2) * 31 + i * 7919L);
         for (int j = 1; j <= 5; j++) {                // a spark that jumps down the limb, another way every moment
            var to = new net.minecraft.world.phys.Vec3(x + (dice.nextFloat() - 0.3F) * 0.05F * side, top + j * 0.13F, (dice.nextFloat() - 0.5F) * 0.2F);
            Draw.beam(vc, pose, at, to, 0.016F, rgb, 0.6F * k);
            Draw.beam(vc, pose, at, to, 0.005F, 0xFFFFFF, 0.9F * k);
            at = to;
         }
         pose.popPose();
      }
   }

   /** Two curved panes of light standing off the guardian's shoulders. */
   private static void shields(PoseStack pose, VertexConsumer vc, float k, float age, int rgb) {
      for (int side = -1; side <= 1; side += 2) {
         for (int i = 0; i < 3; i++) {
            pose.pushPose();
            pose.mulPose(Axis.YP.rotationDegrees(side * (52 + i * 17)));
            pose.translate(0, 0.42F + 0.02F * Mth.sin(age * 0.1F + i), -0.98F);
            pose.scale(1, 1.55F, 1);
            float a = k * (0.5F + 0.12F * Mth.sin(age * 0.15F + i * 1.3F));
            Draw.ring(vc, pose, 0.15F, 0.165F, 6, 0, 1, rgb, a);
            Draw.ring(vc, pose, 0, 0.15F, 6, 0, 1, rgb, a * 0.28F);
            pose.popPose();
         }
      }
   }
}
