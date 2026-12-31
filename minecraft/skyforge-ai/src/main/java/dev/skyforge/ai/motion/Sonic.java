package dev.skyforge.ai.motion;

import dev.skyforge.client.FlightController;
import com.mojang.blaze3d.vertex.VertexConsumer;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.joml.Vector3f;

/** Going through the sound barrier: a cone of mist that closes in, the bang, rings left hanging in the air, and two white lines after that. */
public final class Sonic {
   /** Blocks a tick. */
   private static final double WALL = 3;
   private static final Map<Integer, Sonic> ALL = new HashMap<>();
   private Vec3 was;
   private int rest, after = -1, wait = -1;
   private boolean past;
   private float mist, mistOld;
   private Vec3 along = new Vec3(0, 0, 1);
   private Vec3 bang = Vec3.ZERO;

   private Sonic() {
   }

   static void clear() {
      ALL.clear();
   }

   public static boolean past(Player p) {
      Sonic s = ALL.get(p.getId());
      return s != null && s.past;
   }

   static void tick(Minecraft mc) {
      ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      for (Player p : mc.level.players()) {
         if (FlightController.flying(p) || ALL.containsKey(p.getId())) {
            ALL.computeIfAbsent(p.getId(), k -> new Sonic()).move(mc, p);
         }
      }
   }

   private void move(Minecraft mc, Player p) {
      mistOld = mist;
      Vec3 now = p.position(), way = was == null ? Vec3.ZERO : now.subtract(was);
      was = now;
      double pace = way.length();
      if (wait >= 0 && wait-- == 0) {
         mc.level.playLocalSound(bang.x, bang.y, bang.z, SoundEvents.GENERIC_EXPLODE.value(), SoundSource.PLAYERS, 5, 0.55F, false);
         mc.level.playLocalSound(bang.x, bang.y, bang.z, SoundEvents.FIREWORK_ROCKET_LARGE_BLAST, SoundSource.PLAYERS, 4, 0.5F, false);
      }
      rest = Math.max(0, rest - 1);
      if (!FlightController.flying(p) || pace > 14 || pace < WALL * 0.72) {
         past = false;
         mist *= 0.6F;
         return;
      }
      way = way.scale(1 / pace);
      Vec3 mid = now.add(0, 0.9 * p.getScale(), 0), across = way.cross(Math.abs(way.y) > 0.9 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = across.cross(way);
      along = way;
      boolean near = !past && rest == 0 && pace < WALL || after > 0;       // mist gathers round the shoulders, wider behind
      after--;
      mist += ((near ? 1 : 0) - mist) * (near ? 0.3F : 0.22F);
      if (!past && pace >= WALL && rest == 0) {
         past = true;
         rest = 50;
         after = 9;
         bang = now;
         Vec3 cam = mc.gameRenderer.getMainCamera().getPosition();
         double far = cam.distanceTo(now);
         if (far < 180) {
            wait = (int)(far / 17);
         }
         boom(mc, p, mid, way, across, up, far);
      } else if (past && pace < WALL * 0.85) {
         past = false;
      }
      if (past && after <= 0) {
         for (int side = -1; side <= 1; side += 2) {
            int n = Math.min(5, (int)pace + 1);
            for (int i = 0; i < n; i++) {
               Puffs.add(mid.subtract(way.scale(1.3 + pace * i / n)).add(across.scale(side * 0.42)), Vec3.ZERO, 0.003F, 0.09F, 0.16F, 24, 0, 1, 0.3F);
            }
         }
      }
   }

   /** The cone itself: rows of soft light that travel with the flyer, too many and too faint to tell apart. */
   static void render(MultiBufferSource.BufferSource buffers, Vec3 cam, float partial) {
      Minecraft mc = Minecraft.getInstance();
      if (mc.level == null) {
         return;
      }
      for (Map.Entry<Integer, Sonic> one : ALL.entrySet()) {
         Sonic s = one.getValue();
         float k = Mth.lerp(partial, s.mistOld, s.mist);
         if (k < 0.03F || !(mc.level.getEntity(one.getKey()) instanceof Player p) || p == mc.player && mc.options.getCameraType().isFirstPerson()) {
            continue;
         }
         Vec3 way = s.along, across = way.cross(Math.abs(way.y) > 0.9 ? new Vec3(1, 0, 0) : new Vec3(0, 1, 0)).normalize(), up = across.cross(way);
         Vec3 mid = p.getPosition(partial).add(0, 0.9 * p.getScale(), 0).subtract(cam);
         VertexConsumer vc = Flames.twice(buffers).getBuffer(Flames.coat());
         Flames.lamp = dev.skyforge.client.gfx.Gfx.shaderPack() ? 0xF00000 : 0xF000F0;
         float time = p.tickCount + partial;
         boolean pack = dev.skyforge.client.gfx.Gfx.shaderPack();
         if (pack) {
            sheet(vc, mid, way, across, up, k, time);        // packs throw away anything very faint, which would leave only dots of the sprites
         }
         for (int row = 0; row < 7 && !pack; row++) {
            float back = row / 6F, r = 0.3F + 2.1F * (float)Math.pow(back, 0.8) * (0.55F + 0.45F * k);
            int n = 14 + row * 4;
            for (int i = 0; i < n; i++) {
               double a = i * Math.PI * 2 / n + row * 0.4 + time * 0.05;
               Vec3 at = mid.add(way.scale(1.1 - back * 1.5)).add(across.scale(Math.cos(a) * r)).add(up.scale(Math.sin(a) * r));
               float ripple = 0.8F + 0.2F * Mth.sin((float)a * 5 + time * 1.7F);
               Flames.sprite(vc, at.toVector3f(), null, 0.3F + back * 0.28F, 1, Flames.HALO, 0, 0xF4FAFF, k * ripple * 0.34F * (1 - back * 0.55F));
            }
         }
         Flames.lamp = 0xF000F0;
         buffers.endBatch(Flames.coat());
      }
   }

   private static void sheet(VertexConsumer vc, Vec3 mid, Vec3 way, Vec3 across, Vec3 up, float k, float time) {
      int rows = 9, n = 40;
      Vector3f none = new Vector3f();
      Vector3f[][] at = new Vector3f[rows + 1][n + 1];
      int[][] c = new int[rows + 1][n + 1];
      for (int r = 0; r <= rows; r++) {
         float back = r / (float)rows, wide = 0.3F + 2.2F * (float)Math.pow(back, 0.8) * (0.55F + 0.45F * k);
         for (int i = 0; i <= n; i++) {
            double a = i % n * Math.PI * 2 / n;
            float streak = 0.5F + 0.5F * Mth.sin((float)a * 7 + Mth.sin((float)a * 3) * 2 + time * 0.5F), soft = Mth.sin((0.08F + back * 0.92F) * Mth.PI);
            at[r][i] = mid.add(way.scale(1.1 - back * 1.5)).add(across.scale(Math.cos(a) * wide)).add(up.scale(Math.sin(a) * wide)).toVector3f();
            c[r][i] = (int)(255 * k * soft * (0.16F + 0.3F * streak)) << 24 | 0xE6EEF6;
         }
      }
      for (int r = 0; r < rows; r++) {
         for (int i = 0; i < n; i++) {
            // the middle of the soft disc in the picture is plain white
            Flames.corner(vc, at[r][i], none, none, 0, 0, c[r][i], 0.125F, 0.625F);
            Flames.corner(vc, at[r + 1][i], none, none, 0, 0, c[r + 1][i], 0.125F, 0.625F);
            Flames.corner(vc, at[r + 1][i + 1], none, none, 0, 0, c[r + 1][i + 1], 0.125F, 0.625F);
            Flames.corner(vc, at[r][i + 1], none, none, 0, 0, c[r][i + 1], 0.125F, 0.625F);
         }
      }
   }

   private static void boom(Minecraft mc, Player p, Vec3 mid, Vec3 way, Vec3 across, Vec3 up, double far) {
      // hung out in front, so the flyer goes through them
      Shots.ring(mid.add(way.scale(13)), way, 0xFFFFFF, 0.6F, 7, 13);
      Shots.ring(mid.add(way.scale(7)), way, Motion.color(p), 0.4F, 5.5F, 13);
      Shots.ring(mid.add(way.scale(1)), way, 0xFFFFFF, 0.5F, 9, 12);
      for (int i = 0; i < 46; i++) {
         double a = i / 46.0 * Math.PI * 2;
         Vec3 out = across.scale(Math.cos(a)).add(up.scale(Math.sin(a)));
         Puffs.add(mid.add(out.scale(0.9)), out.scale(0.42).add(way.scale(0.12)), 0.015F, 0.4F, 1.1F, 20, 0, 1, 0.42F);
      }
      // low down, the ground feels it too
      var hit = p.level().clip(new ClipContext(mid, mid.add(0, -9, 0), ClipContext.Block.COLLIDER, ClipContext.Fluid.ANY, p));
      if (hit.getType() != HitResult.Type.MISS) {
         Vec3 g = hit.getLocation();
         var under = p.level().getBlockState(hit.getBlockPos());
         boolean wet = !under.getFluidState().isEmpty();
         Shots.ring(g.add(0, 0.1, 0), new Vec3(0, 1, 0), wet ? 0xE8F6FF : 0xD8D0C4, 0.5F, 7, 14);
         for (int i = 0; i < 40; i++) {
            double a = i / 40.0 * Math.PI * 2, x = Math.cos(a), z = Math.sin(a);
            Puffs.add(g.add(x, 0.2, z), new Vec3(x * 0.4, 0.05, z * 0.4), 0.02F, 0.3F, 0.9F, 24, 0, wet ? 1 : 0.75F, 0.35F);
            p.level().addParticle(wet ? ParticleTypes.SPLASH : new BlockParticleOption(ParticleTypes.BLOCK, under), g.x + x * 1.5, g.y + 0.1, g.z + z * 1.5, x * 4, 0.5, z * 4);
         }
      }
      if (far < 24) {
         dev.skyforge.ai.mixin.Shake.ai$shake((float)Mth.clamp(1.1 - far / 24, 0.2, 1));
      }
   }
}
