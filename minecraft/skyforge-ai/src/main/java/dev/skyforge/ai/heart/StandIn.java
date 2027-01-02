package dev.skyforge.ai.heart;

import dev.skyforge.ai.gear.Gear;
import java.util.Optional;
import java.util.UUID;
import net.minecraft.network.chat.Component;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

/** The pilot, sitting at home while they fly a suit somewhere else. Touch it and they are back. */
public class StandIn extends ArmorStand {
   private static final EntityDataAccessor<Optional<UUID>> WHO = SynchedEntityData.defineId(StandIn.class, EntityDataSerializers.OPTIONAL_UUID);

   public StandIn(EntityType<? extends StandIn> type, Level level) {
      super(type, level);
   }

   static StandIn of(ServerPlayer p) {
      StandIn s = new StandIn(Gear.STAND_IN.get(), p.level());
      s.entityData.set(WHO, Optional.of(p.getUUID()));
      s.moveTo(p.getX(), p.getY(), p.getZ(), p.getYRot(), 0);
      s.setYBodyRot(p.getYRot());
      s.setYHeadRot(p.getYRot());
      s.setCustomName(p.getName());
      return s;
   }

   public UUID who() {
      return entityData.get(WHO).orElse(null);
   }

   @Override
   protected void defineSynchedData(SynchedEntityData.Builder b) {
      super.defineSynchedData(b);
      b.define(WHO, Optional.empty());
   }

   @Override
   public boolean hurt(DamageSource by, float amount) {
      if (!level().isClientSide && amount > 0 && level().getServer().getPlayerList().getPlayer(who()) instanceof ServerPlayer p && Remote.on(p)) {
         Remote.end(p, "Something is hurting you. Link closed");
         p.hurt(by, amount);
      }
      return false;
   }

   @Override
   public void kill() {
      discard();
   }

   @Override
   public InteractionResult interactAt(Player who, Vec3 at, InteractionHand hand) {
      return InteractionResult.PASS;
   }

   @Override
   public boolean shouldBeSaved() {
      return false;
   }

   @Override
   public boolean isCustomNameVisible() {
      return false;
   }

   @Override
   public Component getName() {
      return getCustomName() == null ? super.getName() : getCustomName();
   }
}
