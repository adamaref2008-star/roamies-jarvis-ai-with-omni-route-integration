package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.DefaultVertexFormat;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.blaze3d.vertex.VertexFormat;
import dev.skyforge.client.gfx.Gfx;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;
import net.neoforged.fml.ModList;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * Real-looking fire: many small painted licks streaming out of a nozzle, each cooling from white through yellow to red as it goes,
 * with a hot core and a soft glow over them. Jets are collected while bodies are drawn and painted together afterwards.
 * It uses the game's own ways of drawing, so shader packs treat it as they treat any other light.
 */
public final class Flames extends RenderType {
   private static final ResourceLocation SHEET = ResourceLocation.fromNamespaceAndPath("skyforge", "textures/effect/fire.png");
   /** Smoke and the coloured part of a flame, which must show against a bright sky. */
   private static final RenderType BODY = create("skyforge_flame", DefaultVertexFormat.NEW_ENTITY, VertexFormat.Mode.QUADS, 65536, false, true,
      CompositeState.builder().setShaderState(RENDERTYPE_ENTITY_TRANSLUCENT_EMISSIVE_SHADER).setTextureState(new TextureStateShard(SHEET, true, false)).setTransparencyState(TRANSLUCENT_TRANSPARENCY)
         .setCullState(NO_CULL).setOverlayState(OVERLAY).setWriteMaskState(COLOR_WRITE).createCompositeState(false));
   /** Light laid on top. */
   private static final RenderType GLOW = create("skyforge_flame_glow", DefaultVertexFormat.NEW_ENTITY, VertexFormat.Mode.QUADS, 65536, false, true,
      CompositeState.builder().setShaderState(RENDERTYPE_EYES_SHADER).setTextureState(new TextureStateShard(SHEET, true, false)).setTransparencyState(LIGHTNING_TRANSPARENCY)
         .setCullState(NO_CULL).setWriteMaskState(COLOR_WRITE).createCompositeState(false));
   /** With a shader pack on, everything see-through goes this way. Packs such as Photon draw anything "glowing", and see-through entities too,
    * as solid, which turns a soft glow into a disc. Particles are the one thing every pack blends. */
   /** What lights the next sprites: fire is its own lamp, smoke has only the day. */
   static int lamp = 0xF000F0;
   private static final RenderType PACK = plain("skyforge_flame_pack", SHEET, COLOR_WRITE);
   private static final RenderType PACK_WHITE = plain("skyforge_glow_pack", ResourceLocation.withDefaultNamespace("textures/misc/white.png"), COLOR_WRITE);
   /** The same shapes once more, only to say how far away they are: packs leave out whatever seems to be no nearer than the sky. */
   private static final RenderType FAR = plain("skyforge_flame_depth", SHEET, DEPTH_WRITE), FAR_WHITE = plain("skyforge_glow_depth", ResourceLocation.withDefaultNamespace("textures/misc/white.png"), DEPTH_WRITE);
   private static MultiBufferSource.BufferSource own;

   /**
    * What to draw into. With a pack on it is a queue of our own, which {@link #settle} empties: Iris holds the game's queue back and lets go of it
    * at some other point of the frame, where the pack no longer counts it as see-through. Everything goes in twice, the second time for its distance.
    */
   static MultiBufferSource twice(MultiBufferSource.BufferSource buffers) {
      if (!Gfx.shaderPack()) {
         return buffers;
      }
      if (own == null) {
         var all = new java.util.LinkedHashMap<RenderType, com.mojang.blaze3d.vertex.ByteBufferBuilder>();
         for (RenderType t : new RenderType[]{PACK, PACK_WHITE, FAR, FAR_WHITE}) {
            all.put(t, new com.mojang.blaze3d.vertex.ByteBufferBuilder(262144));
         }
         own = MultiBufferSource.immediateWithBuffers(all, new com.mojang.blaze3d.vertex.ByteBufferBuilder(1536));
      }
      return t -> t == PACK || t == PACK_WHITE ? com.mojang.blaze3d.vertex.VertexMultiConsumer.create(own.getBuffer(t), own.getBuffer(t == PACK ? FAR : FAR_WHITE)) : buffers.getBuffer(t);
   }

   /** Puts it all on screen, colours first. */
   static void settle() {
      if (own != null) {
         for (RenderType t : new RenderType[]{PACK, PACK_WHITE, FAR, FAR_WHITE}) {
            own.endBatch(t);
         }
      }
   }

   private static RenderType plain(String name, ResourceLocation sheet, WriteMaskStateShard writes) {
      return create(name, DefaultVertexFormat.PARTICLE, VertexFormat.Mode.QUADS, 65536, false, true,
         CompositeState.builder().setShaderState(new ShaderStateShard(net.minecraft.client.renderer.GameRenderer::getParticleShader)).setTextureState(new TextureStateShard(sheet, true, false)).setTransparencyState(TRANSLUCENT_TRANSPARENCY)
            .setCullState(NO_CULL).setLightmapState(LIGHTMAP).setWriteMaskState(writes).createCompositeState(false));
   }

   /** Smoke, and the coloured part of a flame. */
   static RenderType coat() {
      return Gfx.shaderPack() ? PACK : BODY;
   }

   /** Light laid on top. */
   static RenderType gleam() {
      return Gfx.shaderPack() ? PACK : GLOW;
   }

   /** The suits' own beams, rings and lights have the same trouble with packs, and the same cure. */
   static void start() {
      dev.skyforge.ai.mixin.PackGlow.ai$energy(PACK_WHITE);
      dev.skyforge.ai.mixin.PackGlow.ai$fire(PACK_WHITE);
   }

   static final int FLAME = 0, SMOKE = 16, HALO = 32;

   private record Jet(Vector3f root, Vector3f way, float length, float wide, int[] heat, float power, float time, float seed, float wild, Vector3f bend, boolean palm) {
   }

   private static final class Nozzle {
      Vec3 at, last;
      Vector3f way;
      int[] heat;
      float push, wide;
      long seen;
   }

   private static final List<Jet> JETS = new ArrayList<>();
   private static final Map<Integer, Nozzle> NOZZLES = new HashMap<>();
   private static Method shadows;
   private static Object iris;
   private static boolean looked;
   private static Vec3 eye = Vec3.ZERO;
   private static long clock;

   private Flames(String n, VertexFormat f, VertexFormat.Mode m, int b, boolean c, boolean s, Runnable a, Runnable z) {
      super(n, f, m, b, c, s, a, z);
   }

   /** Shader packs draw everything a second time for the shadows; fire has none. */
   static boolean shadow() {
      if (!looked) {
         looked = true;
         if (ModList.get().isLoaded("iris") || ModList.get().isLoaded("oculus")) {
            try {
               Class<?> api = Class.forName("net.irisshaders.iris.api.v0.IrisApi");
               iris = api.getMethod("getInstance").invoke(null);
               shadows = api.getMethod("isRenderingShadowPass");
            } catch (ReflectiveOperationException e) {
               shadows = null;
            }
         }
      }
      try {
         return shadows != null && (Boolean)shadows.invoke(iris);
      } catch (ReflectiveOperationException e) {
         return false;
      }
   }

   /** Takes a jet to be painted later. False when it has to be drawn the old way: in a menu, or in a mirror. */
   static boolean jet(PoseStack pose, float length, float wide, int[] heat, float power, float time, float seed, float wild, int nozzle, boolean palm) {
      if (shadow()) {
         return true;
      }
      if (!Gfx.inLevel() || Gfx.mirroring) {
         return false;
      }
      if (JETS.size() > 260 || length <= 0.01F || power <= 0.01F) {
         return true;
      }
      Matrix4f m = pose.last().pose();
      Vector3f root = m.transformPosition(new Vector3f()), way = m.transformDirection(new Vector3f(0, 1, 0));
      float grown = way.length();
      way.normalize();
      Vector3f bend = new Vector3f();
      if (nozzle != 0) {
         Nozzle n = NOZZLES.computeIfAbsent(nozzle, k -> new Nozzle());
         n.at = eye.add(root.x, root.y, root.z);
         n.way = way;
         n.heat = heat;
         n.push = power;
         n.wide = wide * grown;
         n.seen = clock;
         if (n.last != null) {                          // the far end hangs behind in a turn
            Vec3 gone = n.last.subtract(n.at);
            double along = gone.x * way.x + gone.y * way.y + gone.z * way.z;
            bend.set((float)(gone.x - way.x * along), (float)(gone.y - way.y * along), (float)(gone.z - way.z * along)).mul(palm ? 0.2F : 0.55F);
            float most = length * (palm ? 0.22F : 0.7F);
            if (bend.length() > most) {
               bend.normalize(most);
            }
         }
      }
      JETS.add(new Jet(root, way, length * grown, wide * grown, heat, power, time, seed, wild, bend, palm));
      return true;
   }

   /** Where the eye is this frame; asked before anything is drawn. */
   static void begin(Vec3 cam) {
      eye = cam;
      JETS.clear();
   }

   static void clear() {
      Jets.wearer = null;
      JETS.clear();
      NOZZLES.clear();
   }

   /** Leaves burning scraps along the path every nozzle has flown since the last tick. */
   static void tick() {
      clock++;
      NOZZLES.values().removeIf(n -> clock - n.seen > 3);
      for (var key : NOZZLES.entrySet()) {
         Nozzle n = key.getValue();
         if (n.at == null) {
            continue;
         }
         if (key.getKey() % 16 == 1) {                  // the right foot shines for both
            Lamps.jet(key.getKey(), n.at, new Vec3(n.way), n.push);
         }
         Vec3 from = n.last == null || n.last.distanceToSqr(n.at) > 64 ? n.at : n.last;
         n.last = n.at;
         if (n.push < 0.25F || n.at.distanceToSqr(eye) > 3600) {
            continue;
         }
         Vec3 way = new Vec3(n.way), step = n.at.subtract(from);
         double far = step.length();
         boolean main = n.wide > 0.1F;
         if (!main) {                                   // the palms only burn, they leave nothing behind
            continue;
         }
         int count = Math.min(main ? 7 : 3, 1 + (int)(far / (main ? 0.32 : 0.8)));
         for (int i = 0; i < count; i++) {
            Vec3 at = n.at.subtract(step.scale(i / (double)count)).add(way.scale(n.wide * (main ? 5 : 2)));
            Puffs.fire(at, way.scale(0.1 + 0.16 * n.push), 0.02F, n.wide * (0.9F + 0.4F * n.push), n.wide * 1.2F, main ? 7 : 4, n.heat);
         }
         if (main && far > 0.9 && clock % 2 == 0) {     // thin smoke, well behind
            Puffs.add(from.add(way.scale(1.2)), way.scale(0.08), 0.03F, 0.2F, 0.6F, 26, 0, 0.6F, 0.16F);
         }
         if (clock % 3 == 0) {
            Puffs.spark(n.at.add(way.scale(0.3)), way.scale(0.3 + 0.2 * n.push), n.heat[1]);
         }
      }
   }

   static void render(MultiBufferSource.BufferSource buffers) {
      if (JETS.isEmpty()) {
         return;
      }
      VertexConsumer vc = twice(buffers).getBuffer(coat());
      for (Jet j : JETS) {
         body(vc, j);
      }
      buffers.endBatch(coat());
      vc = twice(buffers).getBuffer(gleam());
      for (Jet j : JETS) {
         heart(vc, j);
      }
      buffers.endBatch(gleam());
      JETS.clear();
   }

   private static Vector3f along(Jet j, float t, float shake) {
      float sway = j.wide * j.wild * t * shake;
      return new Vector3f(j.way).mul(j.length * t).add(j.root).add(j.bend.x * t * t, j.bend.y * t * t, j.bend.z * t * t)
         .add(Mth.sin(j.time * 1.7F - t * 7 + j.seed) * sway, Mth.sin(j.time * 1.3F - t * 6 + j.seed * 2) * sway, Mth.cos(j.time * 1.5F - t * 8 + j.seed) * sway);
   }

   private static void body(VertexConsumer vc, Jet j) {
      float far = j.root.length();
      int n = Mth.clamp((int)(j.length / j.wide * 2.2F), 10, 28);
      if (far > 26) {
         n = Math.max(5, n / 3);
      }
      float run = j.time * (0.09F + 0.05F * j.power);
      for (int i = n - 1; i >= 0; i--) {
         float t = (i + Mth.frac(run * n)) / n, gone = i - Mth.floor(run * n);     // each lick keeps its face while it travels
         float mine = Mth.frac(Mth.sin(gone * 12.99F + j.seed) * 437.5F);
         Vector3f at = along(j, t, 1.5F);
         float size = j.wide * ((j.palm ? 0.75F : 0.95F) + 0.8F * Mth.sin(Math.min(1, t * 2.4F) * Mth.HALF_PI)) * (0.88F + 0.26F * mine) * (1 - 0.66F * t * t);   // full near the nozzle, drawn to a point
         float a = Math.min(1, t * 9 + (j.palm ? 0.9F : 0.25F)) * (float)Math.pow(1 - t, 0.6) * Math.min(1, j.power * 2.6F);
         sprite(vc, at, j.way, size, 2.1F, FLAME + (int)(mine * 16 + j.time * 0.5F) % 16, mine * 6.28F, heat(j.heat, 0.1F + t * (1 + 0.3F * mine)), a * near(at));
      }
   }

   private static void heart(VertexConsumer vc, Jet j) {
      Vector3f at = along(j, 0.02F, 0);
      float beat = 0.9F + 0.1F * Mth.sin(j.time * 2.7F + j.seed), strong = Math.min(1, j.power * 1.6F) * light();
      boolean pack = Gfx.shaderPack();                   // a pack makes its own bloom round the flame
      if (!pack) {
         sprite(vc, at, j.way, j.wide * 2.8F * beat, 1.3F, HALO, 0, j.heat[1], 0.4F * strong * near(at));
         at = along(j, 0.34F, 1);
         sprite(vc, at, j.way, j.wide * 3, 2, HALO, 0, j.heat[2], 0.18F * strong * near(at));
      }
      if (j.palm) {                                      // the palm itself is hot
         sprite(vc, new Vector3f(j.root), null, j.wide * 2.1F * beat, 1, HALO, 0, 0xFFFFFF, strong * near(j.root));
         if (!pack) {
            sprite(vc, new Vector3f(j.root), null, j.wide * 3, 1, HALO, 0, j.heat[2], 0.7F * strong * near(j.root));
         }
      }
      int n = j.root.length() > 26 ? 3 : 7;
      float run = j.time * 0.16F;
      for (int i = 0; i < n; i++) {
         float t = (i + Mth.frac(run * n)) / n, mine = Mth.frac(Mth.sin((i - Mth.floor(run * n)) * 7.13F + j.seed) * 311.7F);
         at = along(j, t * 0.55F, 0.8F);
         sprite(vc, at, j.way, j.wide * (0.95F - 0.35F * t), 2.3F, FLAME + (int)(mine * 16 + j.time) % 16, mine * 6.28F, Jets.mix(0xFFFFFF, j.heat[1], t), (1 - t) * 0.8F * strong * near(at));
      }
   }

   /** Four colours, from the nozzle to the last scrap. */
   static int heat(int[] c, float t) {
      t = Mth.clamp(t, 0, 0.999F) * 3;
      int i = (int)t;
      return Jets.mix(c[i], c[i + 1], t - i);
   }

   /** Thins out right in front of the eyes. */
   private static float near(Vector3f at) {
      float k = Mth.clamp((at.length() - 0.9F) / 1.8F, 0, 1);
      return k * k * (3 - 2 * k);
   }

   /** Shader packs brighten anything that glows until it is white: give them deeper colours and less light on top. */
   private static float deep(int c) {
      return (float)Math.pow(c / 255F, 1.5);
   }

   static float light() {
      return Gfx.shaderPack() ? 0.5F : 0.8F;
   }

   /** A ring lying on water. */
   static void flat(VertexConsumer vc, double x, double y, double z, float half, int rgb, float alpha) {
      int a = (int)(Mth.clamp(alpha, 0, 1) * 255);
      if (a < 3) {
         return;
      }
      Vector3f at = new Vector3f((float)x, (float)y, (float)z), u = new Vector3f(half, 0, 0), v = new Vector3f(0, 0, half);
      int c = a << 24 | rgb;
      corner(vc, at, u, v, -1, -1, c, 0.25F, 0.5F);
      corner(vc, at, u, v, -1, 1, c, 0.25F, 0.75F);
      corner(vc, at, u, v, 1, 1, c, 0.5F, 0.75F);
      corner(vc, at, u, v, 1, -1, c, 0.5F, 0.5F);
   }

   /** One painted quad facing the eye, drawn out along {@code way} as far as that is seen from the side. */
   static void sprite(VertexConsumer vc, Vector3f at, Vector3f way, float half, float drawn, int frame, float turn, int rgb, float alpha) {
      int a = (int)(Mth.clamp(alpha, 0, 1) * 255);
      if (a < 3) {
         return;
      }
      Vector3f view = new Vector3f(at).normalize(), v = null;
      float side = 0;
      if (way != null) {
         v = new Vector3f(way).sub(new Vector3f(view).mul(way.dot(view)));
         side = v.length();
      }
      if (side < 0.12F) {                                // end on: any way up will do
         v = Math.abs(view.y) > 0.95F ? new Vector3f(1, 0, 0) : new Vector3f(0, 1, 0);
         v.sub(new Vector3f(view).mul(v.dot(view))).normalize().rotateAxis(turn, view.x, view.y, view.z);
         side = 0;
      } else {
         v.normalize();
      }
      Vector3f u = new Vector3f(v).cross(view).mul(half);
      v.mul(half * (1 + (drawn - 1) * side));
      float u0, v0, wide;
      if (frame == HALO) {
         u0 = 0;
         v0 = 0.5F;
         wide = 0.25F;
      } else {
         u0 = (frame % 16 % 4 + frame / 16 * 4) * 0.125F;
         v0 = frame % 16 / 4 * 0.125F;
         wide = 0.125F;
      }
      if (Gfx.shaderPack()) {
         rgb = (int)(deep(rgb >> 16 & 255) * 255) << 16 | (int)(deep(rgb >> 8 & 255) * 255) << 8 | (int)(deep(rgb & 255) * 255);
      }
      int c = a << 24 | rgb & 0xFFFFFF;
      corner(vc, at, u, v, -1, -1, c, u0, v0);
      corner(vc, at, u, v, -1, 1, c, u0, v0 + wide);
      corner(vc, at, u, v, 1, 1, c, u0 + wide, v0 + wide);
      corner(vc, at, u, v, 1, -1, c, u0 + wide, v0);
   }

   static void corner(VertexConsumer vc, Vector3f at, Vector3f u, Vector3f v, float a, float b, int c, float tu, float tv) {
      vc.addVertex(at.x + u.x * a + v.x * b, at.y + u.y * a + v.y * b, at.z + u.z * a + v.z * b, c, tu, tv, OverlayTexture.NO_OVERLAY, lamp, 0, 1, 0);
   }
}
