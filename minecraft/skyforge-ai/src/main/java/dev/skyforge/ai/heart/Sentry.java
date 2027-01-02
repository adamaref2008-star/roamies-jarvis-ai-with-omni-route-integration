package dev.skyforge.ai.heart;

import dev.skyforge.registry.ModContent;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.level.TicketType;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.NeutralMob;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.monster.warden.Warden;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/**
 * An empty suit on its own autopilot: it keeps watch over the place where it stood, fights whatever hostile comes near and
 * goes back to its spot when it is told to. It remembers that spot itself (ParkedSuit.home), so nothing is lost if the game stops.
 */
final class Sentry {
   private static final double REACH = 26;
   private static final List<Watch> ALL = new ArrayList<>();

   private static final class Watch {
      ParkedSuit s;
      Vec3 post, speed = Vec3.ZERO;
      LivingEntity foe;
      int age, reload = 20, aim, lost;
   }

   private Sentry() {
   }

   static void listen() {
      NeoForge.EVENT_BUS.addListener((ServerTickEvent.Post e) -> tick(e.getServer()));
      NeoForge.EVENT_BUS.addListener((ServerStoppedEvent e) -> ALL.clear());
   }

   static boolean on(ParkedSuit s) {
      return ALL.stream().anyMatch(w -> w.s == s);
   }

   /** It is wanted for something else; where it goes now is up to whoever asked. */
   static void drop(ParkedSuit s) {
      ALL.removeIf(w -> w.s == s);
   }

   static void start(ParkedSuit s) {
      if (on(s)) {
         return;
      }
      if (s.home == null) {
         s.home = Party.Home.of(s);
      }
      Watch w = new Watch();
      w.s = s;
      w.post = s.home.at();
      ALL.add(w);
      Party.lift(s);
      s.level().playSound(null, s, ModContent.THRUSTER_START.get(), SoundSource.PLAYERS, 0.7F, 1);
   }

   /** Back to its spot. */
   static void stop(ParkedSuit s) {
      drop(s);
      Party.home(s, 0);
   }

   private static boolean foe(ServerPlayer p, ParkedSuit s, LivingEntity e) {
      return e instanceof Enemy && e.isAlive() && !e.isRemoved() && !e.hasCustomName() && !(e instanceof Warden) && !e.isAlliedTo(p)
         && (!(e instanceof NeutralMob) || e instanceof Mob m && m.isAggressive());
   }

   private static void tick(MinecraftServer server) {
      for (Watch w : List.copyOf(ALL)) {
         ParkedSuit s = w.s;
         ServerPlayer p = s.owner() == null ? null : server.getPlayerList().getPlayer(s.owner());
         if (s.isRemoved()) {
            ALL.remove(w);
         } else if (p == null) {                                  // nobody left to answer for it
            stop(s);
         } else {
            fly(p, w);
         }
      }
   }

   private static void fly(ServerPlayer p, Watch w) {
      ParkedSuit s = w.s;
      ServerLevel level = (ServerLevel)s.level();
      w.age++;
      if (w.age % 60 == 1) {                                     // the place stays awake, however far off its owner is
         BlockPos at = s.blockPosition();
         level.getChunkSource().addRegionTicket(TicketType.PORTAL, new ChunkPos(at), 3, at);
      }
      if (w.foe != null && (!foe(p, s, w.foe) || w.foe.level() != level || w.foe.distanceToSqr(w.post) > (REACH + 10) * (REACH + 10) || w.lost > 120)) {
         w.foe = null;
         w.lost = 0;
      }
      if (w.foe == null && w.age % 10 == 0) {
         w.foe = level.getEntitiesOfClass(LivingEntity.class, AABB.ofSize(w.post, REACH * 2, 28, REACH * 2), e -> foe(p, s, e) && clear(level, s, e)).stream()
            .min(Comparator.comparingDouble(s::distanceToSqr)).orElse(null);
      }
      LivingEntity foe = w.foe;
      Vec3 want;
      if (foe != null) {
         double a = w.age * 0.04, r = foe.getBbWidth() * 0.6 + 6.5;
         want = foe.getBoundingBox().getCenter().add(Math.cos(a) * r, 2.2 + Math.sin(w.age * 0.07) * 0.4, Math.sin(a) * r);
      } else {
         double a = w.age * 0.012;
         want = w.post.add(Math.cos(a) * 5, 3 + Math.sin(w.age * 0.05) * 0.3, Math.sin(a) * 5);
      }
      for (int i = 0; i < 6 && level.getBlockState(BlockPos.containing(want.x, want.y + 0.9, want.z)).isSuffocating(level, BlockPos.containing(want)); i++) {
         want = want.add(0, 1, 0);
      }
      Vec3 gap = want.subtract(s.position());
      double far = gap.length();
      Vec3 go = far < 1.0E-3 ? Vec3.ZERO : gap.scale(Math.min(far > 14 ? 1.3 : foe == null ? 0.3 : 0.8, far * 0.14) / far);
      w.speed = w.speed.lerp(go, 0.2);
      s.setPos(s.position().add(w.speed));
      s.setDeltaMovement(Vec3.ZERO);
      s.fallDistance = 0;
      double flat = w.speed.horizontalDistance();
      float yaw = foe != null && flat < 0.9 ? Party.to(s, foe.position()) : flat > 0.03 ? (float)(Mth.atan2(w.speed.z, w.speed.x) * Mth.RAD_TO_DEG) - 90 : s.getYRot();
      s.face(Mth.rotLerp(0.3F, s.getYRot(), yaw));
      if (w.reload > 0) {
         w.reload--;
      }
      if (foe != null) {
         w.lost = clear(level, s, foe) ? 0 : w.lost + 1;
         if (w.reload == 0 && w.lost == 0 && s.distanceToSqr(foe) < 22 * 22) {
            w.reload = 15 + level.random.nextInt(8);
            w.aim = 13;
         }
      }
      if (w.aim > 0) {
         w.aim--;
         if (foe == null) {
            w.aim = 0;
         } else {
            Vec3 line = foe.getBoundingBox().getCenter().subtract(s.getEyePosition());
            s.setXRot((float)-(Mth.atan2(line.y, line.horizontalDistance()) * Mth.RAD_TO_DEG));
            s.face(Mth.rotLerp(0.7F, s.getYRot(), Party.to(s, foe.position())));
            if (w.aim == 8) {
               Party.shoot(p, s, foe);
            }
         }
      } else {
         s.setXRot(s.getXRot() * 0.8F);
      }
      s.state((flat > 0.5 && w.aim == 0 ? ParkedSuit.FLYING : ParkedSuit.HOVER) | (w.aim > 0 ? ParkedSuit.AIM : 0));
   }

   private static boolean clear(ServerLevel level, ParkedSuit s, LivingEntity e) {
      return level.clip(new ClipContext(s.getEyePosition(), e.getBoundingBox().getCenter(), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, s)).getType() == HitResult.Type.MISS;
   }
}
