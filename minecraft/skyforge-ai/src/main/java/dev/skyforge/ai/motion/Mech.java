package dev.skyforge.ai.motion;

import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.SuitRender;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import org.joml.Vector3f;

/** Solid machine parts drawn straight from code: boxes, tapered bars, pistons. Sizes are in pixels, sixteen to a block, as in a model. */
final class Mech {
   private static final RenderType METAL = RenderType.entityCutoutNoCull(ResourceLocation.fromNamespaceAndPath("skyforge", "textures/entity/mech.png"));
   private static final RenderType LAMP = RenderType.eyes(ResourceLocation.withDefaultNamespace("textures/misc/white.png"));
   static final int STEEL = 0xFF8A929E, DARK = 0xFF343A44;

   /** A suit's own two paints and its light. */
   record Paint(int main, int trim, int glow) {
   }

   private static final Map<ResourceLocation, int[]> READ = new HashMap<>();

   private final PoseStack pose;
   private final VertexConsumer out;
   private final int light;
   /** Two rounds: the metal first, then whatever shines. The game can only fill one queue at a time. */
   final boolean lamps;

   Mech(PoseStack pose, MultiBufferSource buffers, int light, boolean lamps) {
      this.pose = pose;
      this.lamps = lamps;
      this.light = lamps ? 0xF000F0 : light;
      out = buffers.getBuffer(lamps ? LAMP : METAL);
   }

   static void forget() {
      READ.clear();
   }

   static Paint paint(LivingEntity e) {
      Suit suit = SuitHelper.active(e);
      if (suit == null) {
         return new Paint(STEEL, DARK, 0xFF70E8FF);
      }
      ItemStack chest = SuitHelper.socket(e);
      int[] c = READ.computeIfAbsent(SuitArmorItem.texture(suit, SuitArmorItem.paint(chest), false), Mech::read);
      return new Paint(c[0], c[1], 0xFF000000 | SuitRender.glowColor(suit));
   }

   /** The two paints a suit's picture has most of, told apart. */
   private static int[] read(ResourceLocation at) {
      int[] none = {STEEL, DARK};
      Minecraft mc = Minecraft.getInstance();
      NativeImage im = null;
      boolean ours = false;
      try {
         if (mc.getTextureManager().getTexture(at) instanceof DynamicTexture d) {
            im = d.getPixels();
         } else {
            var file = mc.getResourceManager().getResource(at);
            if (file.isPresent()) {
               try (var in = file.get().open()) {
                  im = NativeImage.read(in);
                  ours = true;
               }
            }
         }
         if (im == null) {
            return none;
         }
         Map<Integer, long[]> sums = new HashMap<>();
         for (int y = 0; y < im.getHeight(); y += 2) {
            for (int x = 0; x < im.getWidth(); x += 2) {
               int c = im.getPixelRGBA(x, y), r = c & 255, g = c >> 8 & 255, b = c >> 16 & 255;
               if ((c >>> 24) < 200 || Math.max(r, Math.max(g, b)) < 95) {
                  continue;
               }
               long[] s = sums.computeIfAbsent(r / 52 << 8 | g / 52 << 4 | b / 52, k -> new long[4]);
               s[0]++;
               s[1] += r;
               s[2] += g;
               s[3] += b;
            }
         }
         var best = sums.values().stream().sorted((a, b) -> Float.compare(weight(b), weight(a))).toList();
         if (best.isEmpty()) {
            return none;
         }
         int main = mean(best.get(0)), trim = DARK;
         for (long[] s : best) {
            int c = mean(s);
            float[] a = hue(c), b = hue(main);                   // another colour, not a lighter shade of the same
            if (Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]) > 0.55F) {
               trim = lift(c);
               break;
            }
         }
         return new int[]{lift(main), trim};
      } catch (java.io.IOException | IllegalStateException e) {
         return none;
      } finally {
         if (ours && im != null) {
            im.close();
         }
      }
   }

   /** A suit is known by its colour: greys and near-whites have to cover more of it to count as much. */
   private static float weight(long[] s) {
      float top = Math.max(1, Math.max(s[1], Math.max(s[2], s[3]))), low = Math.min(s[1], Math.min(s[2], s[3]));
      float lit = top / s[0] > 205 ? 0.4F : 1;               // painted-on light is not paint
      return s[0] * lit * (0.6F + 0.6F * (1 - low / top));
   }

   private static float[] hue(int c) {
      float r = c >> 16 & 255, g = c >> 8 & 255, b = c & 255, top = Math.max(1, Math.max(r, Math.max(g, b)));
      return new float[]{r / top, g / top, b / top};
   }

   /** The picture's colours have its shadows mixed in. */
   private static int lift(int c) {
      int top = Math.max(1, Math.max(c >> 16 & 255, Math.max(c >> 8 & 255, c & 255)));
      return shade(c, Math.min(1.5F, Math.max(1, 205F / top)));
   }

   private static int mean(long[] s) {
      return 0xFF000000 | (int)(s[1] / s[0]) << 16 | (int)(s[2] / s[0]) << 8 | (int)(s[3] / s[0]);
   }

   static int shade(int c, float k) {
      return c & 0xFF000000 | Mth.clamp((int)((c >> 16 & 255) * k), 0, 255) << 16 | Mth.clamp((int)((c >> 8 & 255) * k), 0, 255) << 8 | Mth.clamp((int)((c & 255) * k), 0, 255);
   }

   /** A box between two corners, its far end (along y) drawn in by {@code taper}: 1 is straight, 0 a point. */
   void box(float x0, float y0, float z0, float x1, float y1, float z1, float taper, int argb) {
      if (lamps) {
         return;
      }
      solid(x0, y0, z0, x1, y1, z1, taper, argb);
   }

   void lamp(float x0, float y0, float z0, float x1, float y1, float z1, int argb, float bright) {
      if (lamps && bright > 0.02F) {
         solid(x0, y0, z0, x1, y1, z1, 1, shade(argb, bright));
      }
   }

   private void solid(float x0, float y0, float z0, float x1, float y1, float z1, float taper, int c) {
      float mx = (x0 + x1) / 2, mz = (z0 + z1) / 2, hx = (x1 - x0) / 2 * taper, hz = (z1 - z0) / 2 * taper;
      Vector3f a = p(x0, y0, z0), b = p(x1, y0, z0), d = p(x1, y0, z1), e = p(x0, y0, z1);
      Vector3f f = p(mx - hx, y1, mz - hz), g = p(mx + hx, y1, mz - hz), h = p(mx + hx, y1, mz + hz), i = p(mx - hx, y1, mz + hz);
      float w = x1 - x0, t = y1 - y0, l = z1 - z0;
      quad(b, a, f, g, 0, 0, -1, w, t, c);
      quad(e, d, h, i, 0, 0, 1, w, t, c);
      quad(a, e, i, f, -1, 0, 0, l, t, c);
      quad(d, b, g, h, 1, 0, 0, l, t, c);
      quad(e, a, b, d, 0, -1, 0, l, w, c);
      quad(f, i, h, g, 0, 1, 0, l, w, c);
   }

   private static Vector3f p(float x, float y, float z) {
      return new Vector3f(x / 16, y / 16, z / 16);
   }

   private void quad(Vector3f a, Vector3f b, Vector3f c, Vector3f d, float nx, float ny, float nz, float w, float t, int argb) {
      float u = 0.5F, v = 0.5F;                          // one whole panel to a face, with its lit edge
      v(a, argb, u, 0, nx, ny, nz);
      v(b, argb, 0, 0, nx, ny, nz);
      v(c, argb, 0, v, nx, ny, nz);
      v(d, argb, u, v, nx, ny, nz);
   }

   private void v(Vector3f a, int argb, float u, float v, float nx, float ny, float nz) {
      out.addVertex(pose.last(), a.x, a.y, a.z).setColor(argb).setUv(u, v).setOverlay(OverlayTexture.NO_OVERLAY).setLight(light).setNormal(pose.last(), nx, ny, nz);
   }

   /** Stands the pen at {@code from} (in blocks) with y running to {@code to} and z leaning towards {@code back}. Returns the length in pixels. Pop when done. */
   float stand(Vector3f from, Vector3f to, Vector3f back) {
      Vector3f y = new Vector3f(to).sub(from);
      float l = y.length();
      if (l < 1.0E-4F) {
         y.set(0, 1, 0);
      } else {
         y.div(l);
      }
      Vector3f x = new Vector3f(y).cross(back);
      if (x.lengthSquared() < 1.0E-5F) {
         x.set(1, 0, 0);
      }
      x.normalize();
      Vector3f z = new Vector3f(x).cross(y).normalize();
      pose.pushPose();
      pose.translate(from.x, from.y, from.z);
      pose.mulPose(new org.joml.Quaternionf().setFromNormalized(new org.joml.Matrix3f(x, y, z)));
      return l * 16;
   }

   void pop() {
      pose.popPose();
   }

   PoseStack pose() {
      return pose;
   }

   /** A sleeve and the bright rod that slides in it, from one point to another. */
   void piston(Vector3f from, Vector3f to, Vector3f back, float sleeve, float r) {
      float l = stand(from, to, back);
      box(-r, 0, -r, r, Math.min(sleeve, l), r, 1, DARK);
      box(-r * 0.55F, Math.min(sleeve, l) - 0.4F, -r * 0.55F, r * 0.55F, l, r * 0.55F, 1, 0xFFC8D0DA);
      pop();
   }

   static boolean firing(LivingEntity e) {
      var s = ClientState.POSES.get(e.getId());
      return s != null && s.firing();
   }
}
