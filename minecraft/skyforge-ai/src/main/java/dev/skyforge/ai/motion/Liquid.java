package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.view.Look;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Player;
import org.joml.Vector3f;

/**
 * Liquid metal: a skin of little square cells that swell and sink like something poured. It runs ahead of a nano suit as it comes on or goes,
 * pools where a plate is being mended, gathers on a gauntlet that changes into a weapon, and stands thick on the chest as emergency plating.
 */
public final class Liquid {
   private static final RenderType METAL = RenderType.entityCutoutNoCull(ResourceLocation.withDefaultNamespace("textures/misc/white.png")), SHINE = RenderType.eyes(ResourceLocation.withDefaultNamespace("textures/misc/white.png"));
   private static final int MEND = 26, MORPH = 16;
   private static final Map<Integer, Liquid> ALL = new HashMap<>();

   private final int[] wear = {-1, -1, -1, -1};
   private int mend = 100, where, spot, form = -1, morph = 100;
   private float plate, plateOld;
   private int plated;

   /** One part of the body: which it is, its box in pixels, when the metal reaches it and where from. */
   private record Shell(int part, float x, float y, float z, int w, int h, int d, float start, float time, float fx, float fy, float fz) {
   }

   private static final Shell[] SHELLS = {
      new Shell(0, -4, 0, -2, 8, 12, 4, 0, 13, 0, 3.7F, -2.4F),
      new Shell(1, -3, -2, -2, 4, 12, 4, 6, 15, 1, 0, 0), new Shell(2, -1, -2, -2, 4, 12, 4, 6, 15, -1, 0, 0),
      new Shell(3, -2, 0, -2, 4, 12, 4, 10, 17, 0, 0, 0), new Shell(4, -2, 0, -2, 4, 12, 4, 10, 17, 0, 0, 0),
      new Shell(5, -4, -8, -4, 8, 8, 8, 15, 15, 0, 0, 0)};
   private static final float[] FAR = {9.6F, 11, 11, 12.6F, 12.6F, 10};

   private Liquid() {
   }

   static void clear() {
      ALL.clear();
   }

   public static void plated(com.google.gson.JsonObject o) {
      ALL.computeIfAbsent(o.get("who").getAsInt(), k -> new Liquid()).plated = o.get("ticks").getAsInt();
   }

   static void tick(Minecraft mc) {
      ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      for (Player p : mc.level.players()) {
         var suit = SuitHelper.active(p);
         if (suit == null || !suit.nano()) {
            ALL.remove(p.getId());
            continue;
         }
         ALL.computeIfAbsent(p.getId(), k -> new Liquid()).move(p);
      }
   }

   private void move(Player p) {
      mend++;
      morph++;
      plateOld = plate;
      plated = Math.max(0, plated - 1);
      plate = Mth.clamp(plate + (plated > 0 ? 0.09F : -0.07F), 0, 1);
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         int i = slot.getIndex(), now = p.getItemBySlot(slot).getDamageValue();
         if (wear[i] > now && mend >= MEND) {
            mend = 0;
            where = i;
            spot = p.getRandom().nextInt(1000);
            p.level().playLocalSound(p.getX(), p.getY() + 1, p.getZ(), SoundEvents.AMETHYST_CLUSTER_STEP, SoundSource.PLAYERS, 0.5F, 0.6F, false);
         }
         wear[i] = now;
      }
      var pose = dev.skyforge.client.ClientState.POSES.get(p.getId());
      int f = pose == null ? 0 : pose.form();
      if (form >= 0 && f != form) {
         morph = 0;
      }
      form = f;
   }

   private static ModelPart part(HumanoidModel<?> m, int i) {
      return switch (i) {
         case 0 -> m.body;
         case 1 -> m.rightArm;
         case 2 -> m.leftArm;
         case 3 -> m.rightLeg;
         case 4 -> m.leftLeg;
         default -> m.head;
      };
   }

   /** How thick the metal stands on a cell, 0 to 1; more than about a half is still moving and shines. */
   private interface Flow {
      float at(Shell s, float x, float y, float z, int seed);
   }

   /** {@code t}: ticks into the suit coming on, or counted backwards when it goes. */
   static void weave(PoseStack pose, MultiBufferSource buffers, int light, HumanoidModel<?> m, float t, int rgb, float time) {
      flow(pose, buffers, light, m, rgb, time, (s, x, y, z, seed) -> {
         float at = (t - s.start) / s.time;
         if (at <= 0 || at >= 1.4F) {
            return 0;
         }
         float dx = x - s.fx, dy = y - s.fy, dz = z - s.fz, far = Mth.sqrt(dx * dx + dy * dy + dz * dz) / FAR[s.part];
         // fingers of it run ahead
         far += 0.09F * Mth.sin(seed * 0.7F) + 0.07F * Mth.sin(x * 1.3F + z * 1.7F + s.part * 2);
         float d = at - far;
         return d <= 0 || d > 0.42F ? 0 : d < 0.06F ? 0.4F + d * 10 : Mth.cos((d - 0.06F) / 0.36F * Mth.HALF_PI);
      });
   }

   static void draw(PoseStack pose, MultiBufferSource buffers, int light, HumanoidModel<?> m, Player p, float partial, float time) {
      Liquid l = ALL.get(p.getId());
      if (l == null) {
         return;
      }
      int rgb = Motion.color(p);
      float mend = l.mend + partial, morph = l.morph + partial, plate = Mth.lerp(partial, l.plateOld, l.plate);
      if (mend < MEND) {
         float k = mend / MEND, wide = 3.4F * Mth.sin(k * Mth.PI);
         int which = switch (l.where) {
            case 0 -> 3 + l.spot % 2;
            case 1 -> 3 + l.spot % 2;
            case 2 -> l.spot % 3;
            default -> 5;
         };
         Shell h = SHELLS[which];
         boolean side = l.spot / 3 % 2 == 0;
         float cx = side ? h.x + h.w * ((l.spot % 7 + 1) / 8F) : h.x + (which == 2 || which == 4 ? h.w : 0), cz = side ? h.z : h.z + h.d / 2F;
         float cy = l.where == 0 ? 10 : h.y + h.h * (0.25F + l.spot % 5 * 0.12F);
         flow(pose, buffers, light, m, rgb, time, (s, x, y, z, seed) -> {
            if (s.part != which) {
               return 0;
            }
            float dx = x - cx, dy = y - cy, dz = z - cz, d = Mth.sqrt(dx * dx + dy * dy + dz * dz) + 0.7F * Mth.sin(seed * 1.3F + time * 0.2F);
            return d > wide ? 0 : 0.35F + 0.5F * (1 - d / Math.max(0.1F, wide));
         });
      }
      if (morph < MORPH) {
         float k = morph / MORPH;
         flow(pose, buffers, light, m, rgb, time, (s, x, y, z, seed) -> {
            if (l.form == 0 ? s.part != 1 : l.form == dev.skyforge.suit.NanoForm.SHIELD.ordinal() ? s.part != 2 : l.form == dev.skyforge.suit.NanoForm.PODS.ordinal() || s.part != 1) {
               return 0;
            }
            float d = k * 1.5F - (y + 2) / 12 - 0.06F * Mth.sin(seed);
            return d < 0 || d > 0.5F ? 0 : Mth.sin(d * 2 * Mth.PI);
         });
      }
      if (plate > 0) {
         flow(pose, buffers, light, m, rgb, time, (s, x, y, z, seed) -> {
            if (s.part != 0 && !(s.part < 3 && y < 3)) {
               return 0;
            }
            float d = Math.abs(y - 4.5F) / 9 + (seed & 7) * 0.03F;
            return plate < d ? 0 : 0.42F + 0.16F * Mth.sin(seed * 0.9F + time * 0.05F);
         });
      }
   }

   private static void flow(PoseStack pose, MultiBufferSource buffers, int light, HumanoidModel<?> m, int rgb, float time, Flow f) {
      int grain = Look.much() < 0.7F ? 2 : 1;
      for (int round = 0; round < 2; round++) {
         VertexConsumer out = buffers.getBuffer(round == 0 ? METAL : SHINE);
         for (Shell s : SHELLS) {
            pose.pushPose();
            part(m, s.part).translateAndRotate(pose);
            for (int face = 0; face < 6; face++) {
               boolean x = face < 2, y = face >= 4;
               int n = x ? s.d : s.w, h = y ? s.d : s.h;
               for (int a = 0; a < n; a += grain) {
                  for (int b = 0; b < h; b += grain) {
                     float u = a + grain / 2F, v = b + grain / 2F, cx, cy, cz;
                     float gap = 1.05F;
                     if (x) {
                        cx = face == 0 ? s.x - gap : s.x + s.w + gap;
                        cy = s.y + v;
                        cz = spread(s.z, s.d, u);
                     } else if (y) {
                        cx = spread(s.x, s.w, u);
                        cy = face == 4 ? s.y - gap : s.y + s.h + gap;
                        cz = spread(s.z, s.d, v);
                     } else {
                        cx = spread(s.x, s.w, u);
                        cy = s.y + v;
                        cz = face == 2 ? s.z - gap : s.z + s.d + gap;
                     }
                     int seed = (a * 31 + b * 17 + face * 57 + s.part * 91) * 7919 >> 3 & 1023;
                     float k = f.at(s, cx, cy, cz, seed);
                     if (k <= 0.03F) {
                        continue;
                     }
                     boolean hot = k > 0.93F && (seed & 7) == 0;
                     if (round == 1 != hot) {
                        continue;
                     }
                     float thick = 0.3F + k * (0.8F + 0.3F * Mth.sin(cx * 0.9F + cy * 0.8F + cz * 0.9F + time * 0.3F)), r = grain * (0.4F + 0.34F * Math.min(1, k * 1.6F));
                     // moving bands of light and dark stand in for a reflection
                     float wave = Mth.sin(cy * 0.62F + (cx + cz) * 0.4F + time * 0.25F), band = 0.86F + 0.2F * wave + (wave > 0.82F ? 0.25F : 0) + 0.04F * Mth.sin(seed * 2.1F);
                     int c = hot ? 0xFF000000 | rgb : Mech.shade(0xFFC9D3E0, band);
                     if (x) {
                        cube(out, pose, cx, cy, cz, thick, r, r, c, light);
                     } else if (y) {
                        cube(out, pose, cx, cy, cz, r, thick, r, c, light);
                     } else {
                        cube(out, pose, cx, cy, cz, r, r, thick, c, light);
                     }
                  }
               }
            }
            pose.popPose();
         }
      }
   }

   /** Cells a little further apart than the body's own pixels, to go round the armour. */
   private static float spread(float from, float size, float at) {
      return from - 1 + (size + 2) * at / size;
   }

   /** Loose cells on their way in from all round, or out of the plates and into the core when {@code home}. */
   static void motes(PoseStack pose, MultiBufferSource buffers, int light, float t, float time, boolean home) {
      int n = (int)(70 * Look.much());
      VertexConsumer out = buffers.getBuffer(METAL);
      for (int i = 0; i < n; i++) {
         float r0 = rnd(i, 1), r1 = rnd(i, 2), r2 = rnd(i, 3), k = (t - r0 * 20) / 13;
         if (k <= 0 || k >= 1) {
            continue;
         }
         float a = r1 * Mth.TWO_PI, high = Mth.lerp(r0, 4, r2 > 0.5F ? 22 : -6);          // the later, the further from the core
         Vector3f far = home ? new Vector3f(Mth.cos(a) * 5, high, Mth.sin(a) * 4) : new Vector3f(Mth.cos(a) * 26, high + 9 * (r2 - 0.5F), Mth.sin(a) * 26);
         Vector3f near = home ? new Vector3f(0, 3.7F, -3) : new Vector3f(Mth.cos(a + 1.2F) * 3.6F, high, Mth.sin(a + 1.2F) * 3);
         float e = home ? k * k : 1 - (1 - k) * (1 - k);
         Vector3f at = far.lerp(near, e);
         if (home) {
            at.x += Mth.cos(a) * 5 * Mth.sin(k * Mth.PI);
            at.z += Mth.sin(a) * 5 * Mth.sin(k * Mth.PI) - 2 * Mth.sin(k * Mth.PI);
         }
         float s = 0.35F + 0.45F * Mth.sin(k * Mth.PI);
         cube(out, pose, at.x, at.y, at.z, s, s, s, Mech.shade(0xFFC9D3E0, 0.9F + 0.25F * Mth.sin(i + time * 0.5F)), light);
      }
   }

   private static float rnd(int i, int k) {
      int h = i * 374761393 + k * 668265263;
      h = (h ^ h >>> 13) * 1274126177;
      return (h >>> 8 & 0xFFFF) / 65536F;
   }

   private static void cube(VertexConsumer out, PoseStack pose, float x, float y, float z, float hx, float hy, float hz, int c, int light) {
      float a = (x - hx) / 16, b = (x + hx) / 16, d = (y - hy) / 16, e = (y + hy) / 16, f = (z - hz) / 16, g = (z + hz) / 16;
      quad(out, pose, c, light, 0, 0, -1, b, d, f, a, d, f, a, e, f, b, e, f);
      quad(out, pose, c, light, 0, 0, 1, a, d, g, b, d, g, b, e, g, a, e, g);
      quad(out, pose, c, light, -1, 0, 0, a, d, f, a, d, g, a, e, g, a, e, f);
      quad(out, pose, c, light, 1, 0, 0, b, d, g, b, d, f, b, e, f, b, e, g);
      quad(out, pose, c, light, 0, -1, 0, a, d, g, a, d, f, b, d, f, b, d, g);
      quad(out, pose, c, light, 0, 1, 0, a, e, f, a, e, g, b, e, g, b, e, f);
   }

   private static void quad(VertexConsumer out, PoseStack pose, int c, int light, float nx, float ny, float nz, float... v) {
      for (int i = 0; i < 4; i++) {
         out.addVertex(pose.last(), v[i * 3], v[i * 3 + 1], v[i * 3 + 2]).setColor(c).setUv(i % 3 == 0 ? 0 : 1, i / 2).setOverlay(OverlayTexture.NO_OVERLAY).setLight(light).setNormal(pose.last(), nx, ny, nz);
      }
   }
}
