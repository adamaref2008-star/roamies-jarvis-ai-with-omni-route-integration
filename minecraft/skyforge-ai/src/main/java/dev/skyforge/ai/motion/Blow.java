package dev.skyforge.ai.motion;

import com.mojang.math.Axis;
import dev.skyforge.ai.mixin.Shake;
import dev.skyforge.net.BeamPayload;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.neoforge.client.event.RenderLivingEvent;
import net.neoforged.neoforge.common.NeoForge;
import org.joml.Vector3f;

/** What a blaster shot does to bodies: whoever fired rocks back, whoever was hit is thrown over. */
final class Blow {
   private static final Map<Integer, Blow> ALL = new HashMap<>();
   private static final float[] KICK = {0.05F, 0.1F, 0.17F, 0.36F}, THROWN = {0.3F, 0.45F, 0.7F, 1.25F}, SHOVE = {0, 0.05F, 0.14F, 0.55F}, SHAKE = {0, 0.15F, 0.35F, 0.9F};
   private Vec3 way;
   private float power;
   private int age, life;
   private boolean hit, pushed;

   private Blow() {
   }

   static void start() {
      NeoForge.EVENT_BUS.addListener(EventPriority.LOWEST, (RenderLivingEvent.Pre<?, ?> e) -> {
         e.getPoseStack().pushPose();
         Blow b = ALL.get(e.getEntity().getId());
         if (b != null) {
            b.turn(e.getEntity(), e);
         }
      });
      NeoForge.EVENT_BUS.addListener((RenderLivingEvent.Post<?, ?> e) -> e.getPoseStack().popPose());
   }

   static void clear() {
      ALL.clear();
   }

   private static void put(LivingEntity e, Vec3 way, float power, int life, boolean hit) {
      Blow b = new Blow();
      b.way = new Vec3(way.x, 0, way.z).normalize();
      b.power = power;
      b.life = life;
      b.hit = hit;
      ALL.put(e.getId(), b);
   }

   static void shot(Player who, BeamPayload shot, int level) {
      Minecraft mc = Minecraft.getInstance();
      Vec3 way = shot.to().subtract(shot.from()).normalize();
      put(who, way.scale(-1), KICK[level], 10 + level * 3, false);
      if (level >= 2) {
         boolean eyes = who == mc.player && mc.options.getCameraType().isFirstPerson();
         Shots.ring(shot.from().add(way.scale(eyes ? 1.6 : 0.3)), way, shot.color(), 0.08F, (0.35F + level * 0.35F) * (eyes ? 0.6F : 1), 7);
      }
      boolean ground = who.onGround();
      if (level == 3 && ground) {                              // the floor feels it too
         Shots.ring(who.position().add(0, 0.06, 0), new Vec3(0, 1, 0), shot.color(), 0.3F, 2.2F, 9);
         for (int i = 0; i < 14; i++) {
            double a = i / 14.0 * Math.PI * 2;
            mc.level.addParticle(ParticleTypes.DUST_PLUME, who.getX(), who.getY() + 0.1, who.getZ(), Math.cos(a) * 0.22, 0.02, Math.sin(a) * 0.22);
         }
      }
      if (who == mc.player) {
         if (SHAKE[level] > 0) {
            Shake.ai$shake(SHAKE[level]);
         }
         Blow mine = ALL.get(who.getId());
         if (!mine.pushed && !dev.skyforge.ai.NanoPilot.on()) {
            mine.pushed = true;
            float force = SHOVE[level] * (who.isShiftKeyDown() ? 0.25F : 1);      // sneaking braces you
            LocalPlayer p = mc.player;
            p.push(-way.x * force, ground ? Math.min(0.12, force * 0.2) : -way.y * force * 0.5, -way.z * force);
         }
      }
      Vec3 boils = dev.skyforge.ai.gear.Steam.meets(mc.level, who, shot.from(), shot.to());
      if (boils != null) {
         Wake.boil(mc, boils, level);
      }
      if (shot.impact()) {
         LivingEntity struck = null;
         double best = 0.6;                                    // a hit ends exactly in the middle of what it hit
         for (LivingEntity e : mc.level.getEntitiesOfClass(LivingEntity.class, AABB.ofSize(shot.to(), 5, 5, 5), k -> k != who)) {
            double d = e.getBoundingBox().getCenter().distanceToSqr(shot.to());
            if (d < best) {
               best = d;
               struck = e;
            }
         }
         if (struck != null) {
            put(struck, way, THROWN[level], 14 + level * 4, true);
         }
      }
   }

   /** The same rocking back, for a shot that only looks heavy: nobody is pushed. */
   static void rock(Player who, BeamPayload shot, int level) {
      put(who, shot.from().subtract(shot.to()), KICK[level] * 0.8F, 12 + level * 3, false);
      if (who == Minecraft.getInstance().player) {
         Shake.ai$shake(SHAKE[level] * 0.7F);
      }
   }

   static void tick() {
      ALL.values().removeIf(b -> ++b.age > b.life);
   }

   /** Up fast, back slowly, with one small rebound for whoever fired. */
   private float now(float partial) {
      float t = Mth.clamp((age + partial) / life, 0, 1), up = hit ? 0.25F : 0.16F;
      if (t < up) {
         return Mth.sin(t / up * Mth.HALF_PI);
      }
      float k = (t - up) / (1 - up);
      return hit ? 1 - k * k * (3 - 2 * k) : (1 - k) * (1 - k) * Mth.cos(k * 4.2F);
   }

   static float recoil(LivingEntity e, float partial) {
      Blow b = ALL.get(e.getId());
      return b == null || b.hit ? 0 : b.now(partial) * b.power / KICK[3];
   }

   private void turn(LivingEntity e, RenderLivingEvent.Pre<?, ?> r) {
      if (e.deathTime > 0) {
         return;
      }
      float angle = now(r.getPartialTick()) * power, mid = hit ? e.getBbHeight() * 0.35F : 0;
      if (!hit && !e.onGround()) {
         angle *= 0.7F;
         mid = e.getBbHeight() * 0.5F;
      }
      Vector3f axis = new Vector3f((float)way.z, 0, (float)-way.x);      // tips the top towards "way"
      r.getPoseStack().translate(0, mid, 0);
      r.getPoseStack().mulPose(Axis.of(axis).rotation(angle));
      r.getPoseStack().translate(0, -mid, 0);
   }
}
