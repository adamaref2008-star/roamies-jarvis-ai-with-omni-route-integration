package dev.skyforge.ai.motion;

import com.google.gson.JsonObject;
import dev.skyforge.ai.care.Care;
import dev.skyforge.ai.view.Look;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
import dev.skyforge.client.Fx;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.registry.ModContent;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.phys.Vec3;

/** Damage you can see: sparks and smoke from broken plates, lights that flicker, jets that cough, and shots on their way to you. */
public final class Hurt {
   private static final Map<Integer, Integer> COUGH = new HashMap<>();
   /** Things about to hit the wearer. */
   public static final List<Projectile> INCOMING = new ArrayList<>();

   private Hurt() {
   }

   public static void clear() {
      COUGH.clear();
      INCOMING.clear();
   }

   public static void cough(JsonObject o) {
      Minecraft mc = Minecraft.getInstance();
      int who = o.get("who").getAsInt();
      COUGH.put(who, 12);
      if (mc.player != null && mc.player.getId() == who && FlightController.flying(mc.player)) {
         Crash.cough();
      }
   }

   static void tick(Minecraft mc) {
      COUGH.replaceAll((k, v) -> v - 1);
      COUGH.values().removeIf(v -> v <= 0);
      for (Player p : mc.level.players()) {
         if (SuitHelper.active(p) == null || p.isInvisible() || p.isSpectator()) {
            continue;
         }
         Integer c = COUGH.get(p.getId());
         if (c != null) {
            Fx.of(p).throttle = c % 5 < 2 ? 0.4F : 0.03F;
            smoke(p, 0.15, 1);
         }
         if (p.distanceToSqr(mc.gameRenderer.getMainCamera().getPosition()) < 48 * 48) {
            for (EquipmentSlot slot : SuitHelper.ARMOR) {
               plate(mc, p, slot);
            }
         }
      }
      if (mc.player.tickCount % 2 == 0) {
         look(mc.player);
      }
   }

   private static void plate(Minecraft mc, Player p, EquipmentSlot slot) {
      float wear = Care.wear(p.getItemBySlot(slot));
      if (wear < Care.SPARKS || p == mc.player && mc.options.getCameraType().isFirstPerson() && slot == EquipmentSlot.HEAD) {
         return;
      }
      float bad = (wear - Care.SPARKS) / (1 - Care.SPARKS);
      var r = p.getRandom();
      double high = p.getBbHeight() * (slot == EquipmentSlot.HEAD ? 0.92 : slot == EquipmentSlot.CHEST ? 0.68 : slot == EquipmentSlot.LEGS ? 0.4 : 0.08);
      if (r.nextFloat() < (0.008F + 0.035F * bad) * Look.much()) {
         float a = r.nextFloat() * Mth.TWO_PI;
         Vec3 at = p.position().add(Math.cos(a) * 0.32, high + r.nextGaussian() * 0.08, Math.sin(a) * 0.32);
         int n = 3 + r.nextInt(3 + (int)(5 * bad));
         for (int i = 0; i < n; i++) {
            p.level().addParticle(ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, Math.cos(a) * 0.5 + r.nextGaussian() * 0.4, r.nextGaussian() * 0.4, Math.sin(a) * 0.5 + r.nextGaussian() * 0.4);
         }
         if (r.nextInt(3) == 0) {
            p.level().playLocalSound(at.x, at.y, at.z, ModContent.SPARK.get(), SoundSource.PLAYERS, 0.25F, 1.3F + r.nextFloat() * 0.5F, false);
         }
      }
      if (wear > Care.FAILING && r.nextFloat() < 0.10F + 0.2F * bad) {
         smoke(p, high, bad);
      }
   }

   private static void smoke(Player p, double high, float thick) {
      Puffs.add(p.position().add(0, high, 0), p.getDeltaMovement().scale(0.4).add(0, 0.03, 0), 0.012F, 0.1F, 0.35F, 26, 0, 0.12F, 0.25F + 0.25F * thick);
   }

   /** How bright the suit's lights are just now, 0 to 1: they stutter with a dying core or a broken chest plate. */
   public static float lights(Player p, float time) {
      var pose = ClientState.POSES.get(p.getId());
      float weak = pose != null && pose.power() < 15 ? 0.45F : 0, broken = Mth.clamp((Care.wear(p.getItemBySlot(EquipmentSlot.CHEST)) - 0.6F) * 1.6F, 0, 0.6F);
      float chance = Math.max(weak, broken);
      if (chance <= 0) {
         return 1;
      }
      // the same stutter for everyone watching: long steady spells, then a burst of it
      int beat = (int)(time / 2) + p.getId() * 31;
      boolean burst = Mth.sin(time * 0.045F + p.getId()) > 0.75F - chance;
      return burst && (beat * 1103515245 + 12345 >>> 16 & 7) < 3 ? 0.1F : 1;
   }

   private static void look(LocalPlayer p) {
      INCOMING.clear();
      if (!Look.INCOMING.get() || SuitHelper.active(p) == null) {
         return;
      }
      Vec3 me = p.getBoundingBox().getCenter(), mine = p.position().subtract(p.xo, p.yo, p.zo);
      for (Projectile q : p.level().getEntitiesOfClass(Projectile.class, p.getBoundingBox().inflate(40))) {
         Vec3 v = q.position().subtract(q.xo, q.yo, q.zo).subtract(mine), to = me.subtract(q.position());
         double pace = v.lengthSqr();
         if (q.getOwner() == p || pace < 0.02 || q.onGround()) {
            continue;
         }
         double t = to.dot(v) / pace;
         if (t > 0 && t < 40 && to.subtract(v.scale(t)).lengthSqr() < 6) {
            INCOMING.add(q);
         }
      }
   }
}
